#!/usr/bin/env python3
"""Supervised Dhan market-data session with local-only PAPER execution.

This runner deliberately contains no broker order-placement calls.
"""
from __future__ import annotations
import math

import logging
import queue
import sys
import threading
import time
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.settings import settings
from dhanhq import DhanContext, MarketFeed, dhanhq
from src.niftybot.authentication import DhanCredentials
from src.niftybot.dhan_adapter import DhanReadOnlyAdapter
from src.niftybot.instrument_master import InstrumentMaster
from src.niftybot.contract_selector import ContractSelector
from src.niftybot.strategy_engine import StrategyEngine
from src.niftybot.risk_manager import RiskManager, RiskState
from src.niftybot.storage import Storage

IST = ZoneInfo("Asia/Kolkata")
UTC = timezone.utc
LOG = logging.getLogger("niftybot.paper_session")
INDEX_SECURITY_ID = "13"  # Dhan NIFTY index identifier, verified previously by user.
FEED_STALE_SECONDS = 20
SLIPPAGE_BPS = 5
BROKERAGE_PER_SIDE = 20.0


def sdk_tick_timestamp(ltt: str) -> datetime:
    """SDK gives LTT as UTC HH:MM:SS. Convert using today's UTC date."""
    parsed = datetime.strptime(str(ltt), "%H:%M:%S").time()
    utc_now = datetime.now(UTC)
    stamp = datetime.combine(utc_now.date(), parsed, tzinfo=UTC)
    # Market session is daytime IST; this also tolerates a UTC date boundary.
    if stamp - utc_now > timedelta(hours=12):
        stamp -= timedelta(days=1)
    elif utc_now - stamp > timedelta(hours=12):
        stamp += timedelta(days=1)
    return stamp.astimezone(IST)


def quote_ltp(adapter, segment: str, security_id: str) -> float:
    result = adapter.quote(segment, [security_id])
    if result.get("status") != "success":
        raise RuntimeError(f"Dhan quote failed for {security_id}: {result}")
    try:
        value = float(result["data"][segment][str(security_id)]["last_price"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Malformed quote for {security_id}: {result}") from exc
    if value <= 0:
        raise RuntimeError("Dhan returned a non-positive LTP")
    return value


class PaperSession:
    def __init__(self):
        if settings.mode != "PAPER":
            raise RuntimeError("Refusing to start: TRADING_MODE must be PAPER")
        settings.validate()
        if not settings.client_id or not settings.access_token:
            raise RuntimeError("DHAN_CLIENT_ID / DHAN_ACCESS_TOKEN missing from .env")

        self.storage = Storage(settings.db_path)
        today = datetime.now(IST).date().isoformat()
        raw = self.storage.get("risk_state")
        if raw and raw.get("trading_date") == today:
            self.state = RiskState(**raw)
        else:
            self.state = RiskState(today)
            self.storage.set("risk_state", self.state.__dict__)

        self.risk = RiskManager(
            self.state,
            capital=settings.capital,
            risk_per_trade=settings.risk_per_trade,
            daily_loss=settings.daily_loss_limit,
            max_trades=settings.max_trades_per_day,
            max_deploy=settings.max_deployment_pct,
            persist=lambda value: self.storage.set("risk_state", value),
        )
        self.position = self.storage.get("paper_position")
        if self.state.open_positions and not self.position:
            raise RuntimeError(
                "A prior PAPER position is flagged open but its details are missing. "
                "Refusing new entries; inspect the local paper state before proceeding."
            )
        if self.position:
            self.state.open_positions = 1
            self.risk._save()

        self.credentials = DhanCredentials(settings.client_id, settings.access_token)
        self.adapter = DhanReadOnlyAdapter(self.credentials)
        self.dhan_context = DhanContext(settings.client_id, settings.access_token)
        self.contracts = InstrumentMaster().fetch()
        self.selector = ContractSelector(self.contracts)
        self.strategy = StrategyEngine(settings.breakout_buffer, candle_minutes=5)

        self.events: queue.Queue = queue.Queue()
        self.connected = threading.Event()
        self.feed = MarketFeed(
            self.dhan_context,
            [(MarketFeed.IDX, INDEX_SECURITY_ID, MarketFeed.Ticker)],
            version="v2",
            on_connect=self._on_connect,
            on_message=self._on_message,
            on_close=self._on_close,
            on_error=self._on_error,
        )
        self.feed_thread = None
        self.last_any_tick = 0.0
        self.last_index_tick = 0.0
        self.last_option_tick = 0.0
        self.last_squareoff_check = 0.0
        self.last_option_poll = 0.0
        self.option_subscription = None
        self.stop_requested = False

    def _seed_opening_range(self, session_date):
        client = dhanhq(self.dhan_context)
        day = session_date.isoformat()
        result = client.intraday_minute_data(
            security_id=INDEX_SECURITY_ID,
            exchange_segment="IDX_I",
            instrument_type="INDEX",
            from_date=day,
            to_date=day,
            interval=5,
        )

        if not isinstance(result, dict) or result.get("status") != "success":
            raise RuntimeError(f"Dhan historical index data failed: {result}")

        data = result.get("data")
        rows = []

        if isinstance(data, dict):
            keys = ("timestamp", "open", "high", "low", "close")
            if not all(k in data for k in keys):
                raise RuntimeError("Dhan historical response is missing candle fields")
            rows = [
                dict(zip(keys, values))
                for values in zip(*(data[k] for k in keys))
            ]
        elif isinstance(data, list):
            rows = data
        else:
            raise RuntimeError("Unrecognized Dhan historical candle response")

        opening = {}
        for row in rows:
            raw_ts = row.get("timestamp")
            if raw_ts is None:
                continue
            if isinstance(raw_ts, (int, float)) or str(raw_ts).isdigit():
                stamp = datetime.fromtimestamp(float(raw_ts), UTC).astimezone(IST)
            else:
                stamp = datetime.fromisoformat(str(raw_ts))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=IST)
                else:
                    stamp = stamp.astimezone(IST)

            if stamp.date() != session_date:
                continue
            if stamp.time() not in (dtime(9, 15), dtime(9, 20), dtime(9, 25)):
                continue

            from src.niftybot.models import Candle
            opening[stamp.time()] = Candle(
                stamp,
                float(row["open"]),
                float(row["high"]),
                float(row["low"]),
                float(row["close"]),
                float(row.get("volume") or 0),
            )

        expected = (dtime(9, 15), dtime(9, 20), dtime(9, 25))
        if any(t not in opening for t in expected):
            raise RuntimeError(
                "Could not recover all three opening candles from Dhan. "
                f"Found: {[str(t) for t in sorted(opening)]}. "
                "Refusing to run without a valid opening range."
            )

        for t in expected:
            self.strategy.strategy.on_candle(opening[t])

        LOG.warning(
            "OPENING RANGE RECOVERED FROM DHAN | high=%.2f | low=%.2f | candles=3",
            self.strategy.strategy.high,
            self.strategy.strategy.low,
        )

    def _on_connect(self, _feed):
        self.connected.set()
        self.events.put(("CONNECTED", None))

    def _on_close(self, _feed):
        self.connected.clear()
        self.events.put(("DISCONNECTED", None))

    def _on_error(self, _feed, error):
        self.events.put(("FEED_ERROR", str(error)))

    def _on_message(self, _feed, data):
        if isinstance(data, dict):
            self.events.put(("TICK", data))

    def _persist_position(self):
        self.storage.set("paper_position", self.position)
        self.state.open_positions = 1 if self.position else 0
        self.risk._save()

    # DECISION_UI_V1: keep selected option contract and paper execution details visible in UI.
    def _update_latest_decision(self, fields):
        history = self.storage.get("strategy_log", [])
        if not isinstance(history, list):
            history = [history] if isinstance(history, dict) else []
        if not history:
            history.append({"time": datetime.now(IST).isoformat()})
        history[-1].update(fields)
        self.storage.set("strategy_log", history[-300:])

    def _append_decision_event(self, event):
        history = self.storage.get("strategy_log", [])
        if not isinstance(history, list):
            history = [history] if isinstance(history, dict) else []
        history.append(event)
        self.storage.set("strategy_log", history[-300:])

    def _enter(self, signal, spot: float):
        if self.position:
            self._update_latest_decision({
                "decision": "SIGNAL NOT ENTERED",
                "entry_status": "NOT ENTERED",
                "reason": "A PAPER position is already open",
            })
            return

        try:
            contract = self.selector.select(spot, signal.side, signal.timestamp.date())
            premium = quote_ltp(self.adapter, contract.exchange_segment, contract.security_id)
        except Exception as exc:
            reason = f"Contract selection or option quote failed: {exc}"
            self._update_latest_decision({
                "decision": "ENTRY REJECTED",
                "entry_status": "REJECTED",
                "spot_at_signal": spot,
                "option_type": signal.side,
                "reason": reason,
            })
            LOG.exception("PAPER entry rejected before risk checks: %s", reason)
            return

        qty = int(contract.lot_size)
        buy_fill = premium * (1 + SLIPPAGE_BPS / 10000)
        stop_trigger = buy_fill * (1 - settings.stop_loss_pct)
        stop_sell_fill = stop_trigger * (1 - SLIPPAGE_BPS / 10000)
        estimated_loss = (buy_fill - stop_sell_fill) * qty + 2 * BROKERAGE_PER_SIDE
        effective_stop = estimated_loss / (buy_fill * qty)
        deployed = 0.0
        approved, reason = self.risk.can_enter(buy_fill, qty, effective_stop, deployed)
        required_cash = buy_fill * qty + BROKERAGE_PER_SIDE
        if required_cash > settings.capital:
            approved, reason = False, "paper cash limit exceeded"

        contract_details = {
            "symbol": contract.trading_symbol,
            "security_id": str(contract.security_id),
            "segment": contract.exchange_segment,
            "strike": float(contract.strike),
            "option_type": str(contract.option_type),
            "expiry": str(contract.expiry),
            "lot_size": qty,
            "quantity": qty,
            "spot_at_signal": float(spot),
            "option_premium": float(premium),
            "simulated_entry_price": float(buy_fill),
            "stop_price": float(buy_fill * (1 - settings.stop_loss_pct)),
            "target_price": float(buy_fill * (1 + settings.target_pct)),
            "estimated_risk": float(estimated_loss),
        }

        if not approved:
            self._update_latest_decision({
                "decision": "ENTRY REJECTED",
                "entry_status": "REJECTED",
                "reason": str(reason),
                **contract_details,
            })
            LOG.warning(
                "SIGNAL REJECTED | %s | %s | premium=%.2f | lot=%s | estimated risk=₹%.2f | %s",
                signal.side, contract.trading_symbol, premium, qty, estimated_loss, reason,
            )
            return

        self.position = {
            "security_id": str(contract.security_id),
            "segment": contract.exchange_segment,
            "symbol": contract.trading_symbol,
            "side": signal.side,
            "option_type": str(contract.option_type),
            "strike": float(contract.strike),
            "expiry": str(contract.expiry),
            "spot_at_signal": float(spot),
            "signal_time": signal.timestamp.isoformat(),
            "quantity": qty,
            "lot_size": qty,
            "entry_reference": premium,
            "entry_price": buy_fill,
            "entry_fee": BROKERAGE_PER_SIDE,
            "stop_price": buy_fill * (1 - settings.stop_loss_pct),
            "target_price": buy_fill * (1 + settings.target_pct),
            "last_price": premium,
            "last_price_time": datetime.now(IST).isoformat(),
            "opened_at": datetime.now(IST).isoformat(),
        }
        self._persist_position()
        self._update_latest_decision({
            "decision": "PAPER POSITION OPEN",
            "entry_status": "ACCEPTED - PAPER ONLY",
            "reason": signal.reason,
            **contract_details,
        })
        self.option_subscription = (MarketFeed.NSE_FNO, str(contract.security_id), MarketFeed.Ticker)
        self.feed.subscribe_symbols([self.option_subscription])
        LOG.warning(
            "PAPER BUY | %s | qty=%d | ref=%.2f | simulated fill=%.2f | stop=%.2f | target=%.2f | estimated max loss incl fees=₹%.2f",
            contract.trading_symbol, qty, premium, buy_fill,
            self.position["stop_price"], self.position["target_price"], estimated_loss,
        )

    def _exit(self, reference_price: float, reason: str):
        if not self.position:
            return
        pos = self.position
        sell_fill = reference_price * (1 - SLIPPAGE_BPS / 10000)
        pnl = (sell_fill - pos["entry_price"]) * pos["quantity"]
        pnl -= pos["entry_fee"] + BROKERAGE_PER_SIDE
        LOG.warning(
            "PAPER SELL | %s | reason=%s | qty=%d | simulated exit=%.2f | net P&L=₹%.2f",
            pos["symbol"], reason, pos["quantity"], sell_fill, pnl,
        )
        self._append_decision_event({
            "time": datetime.now(IST).isoformat(),
            "decision": "PAPER POSITION CLOSED",
            "entry_status": "CLOSED - PAPER ONLY",
            "reason": reason,
            "symbol": pos.get("symbol"),
            "security_id": pos.get("security_id"),
            "strike": pos.get("strike"),
            "option_type": pos.get("option_type", pos.get("side")),
            "expiry": pos.get("expiry"),
            "quantity": pos.get("quantity"),
            "simulated_entry_price": pos.get("entry_price"),
            "simulated_exit_price": sell_fill,
            "target_price": pos.get("target_price"),
            "stop_price": pos.get("stop_price"),
            "net_pnl": pnl,
            "opened_at": pos.get("opened_at"),
        })
        self.position = None
        self.storage.set("paper_position", None)
        self.risk.record_trade(pnl)
        if self.risk.state.realised_pnl <= -settings.daily_loss_limit:
            self.risk.kill()
            LOG.error("DAILY LOSS LIMIT REACHED — kill switch engaged")

    def _handle_tick(self, data):
        try:
            segment = int(data.get("exchange_segment"))
            security_id = str(data.get("security_id"))
            raw_ltp = data.get("LTP")
            if raw_ltp is None:
                return
            try:
                price = float(raw_ltp)
            except (TypeError, ValueError):
                return
            if not math.isfinite(price) or price <= 0:
                return
            if price <= 0:
                return
            self.last_any_tick = time.monotonic()
            if segment == int(MarketFeed.IDX) and security_id == INDEX_SECURITY_ID:
                # Discard the unfinished candle after a feed gap; never trade a stale bar.
                if self.last_index_tick and self.last_any_tick - self.last_index_tick > FEED_STALE_SECONDS:
                    LOG.error("NIFTY feed gap detected; resetting unfinished candle")
                    self.strategy.candles.current = None
                self.last_index_tick = self.last_any_tick
                stamp = sdk_tick_timestamp(data.get("LTT"))
                self.storage.set("last_nifty_tick", {
                    "price": price,
                    "timestamp": stamp.isoformat()
                })

                signal = self.strategy.on_tick(stamp, price, 0)

                # STRATEGY_DECISION_LOG_V1: record every completed candle.
                candle = self.strategy.last_candle
                if candle is not None and candle.timestamp != getattr(self, "_last_logged_candle", None):
                    self._last_logged_candle = candle.timestamp
                    stg = self.strategy.strategy
                    ct = candle.timestamp.time()
                    record = {
                        "time": candle.timestamp.isoformat(),
                        "open": candle.open,
                        "high": candle.high,
                        "low": candle.low,
                        "close": candle.close,
                        "opening_range_high": stg.high,
                        "opening_range_low": stg.low,
                        "buffer": stg.buffer,
                    }

                    if dtime(9, 15) <= ct < dtime(9, 30):
                        record["decision"] = "OPENING RANGE"
                        record["reason"] = (
                            f"Collecting opening candles: {len(stg._opening)}/3"
                        )
                    elif stg.high is None:
                        record["decision"] = "NO TRADE"
                        record["reason"] = "Opening range is not ready"
                    elif ct >= dtime(15, 15):
                        record["decision"] = "NO TRADE"
                        record["reason"] = "Entry cutoff reached (15:15)"
                    else:
                        above = candle.close > stg.high + stg.buffer
                        below = candle.close < stg.low - stg.buffer
                        bullish_body = candle.close > candle.open
                        bearish_body = candle.close < candle.open
                        bullish = above and (
                            not stg.require_body_confirmation or bullish_body
                        )
                        bearish = below and (
                            not stg.require_body_confirmation or bearish_body
                        )
                        record.update({
                            "bullish_breakout": above,
                            "bearish_breakdown": below,
                            "bullish_body": bullish_body,
                            "bearish_body": bearish_body,
                        })
                        if signal:
                            record["decision"] = "SIGNAL " + signal.side
                            record["reason"] = signal.reason
                        elif above and stg.require_body_confirmation and not bullish_body:
                            record["decision"] = "NO TRADE"
                            record["reason"] = "Bullish breakout failed candle-body confirmation"
                        elif below and stg.require_body_confirmation and not bearish_body:
                            record["decision"] = "NO TRADE"
                            record["reason"] = "Bearish breakdown failed candle-body confirmation"
                        else:
                            record["decision"] = "NO TRADE"
                            record["reason"] = "No confirmed opening-range breakout"

                    history = self.storage.get("strategy_log", [])
                    if not isinstance(history, list):
                        history = [history] if isinstance(history, dict) else []
                    history.append(record)
                    self.storage.set("strategy_log", history[-300:])

                if signal:
                    LOG.warning("SIGNAL | %s | spot=%.2f | time=%s", signal.side, price, stamp.isoformat())
                    if not self.risk.state.killed:
                        self._enter(signal, price)
            elif self.position and security_id == self.position["security_id"]:
                self.last_option_tick = self.last_any_tick
                self.position["last_price"] = price
                self.position["last_price_time"] = datetime.now(IST).isoformat()
                self.position["unrealised_pnl"] = (
                    (price - self.position["entry_price"]) * self.position["quantity"]
                    - self.position.get("entry_fee", 0.0)
                )
                self.storage.set("paper_position", self.position)
                if price <= self.position["stop_price"]:
                    self._exit(price, "STOP_LOSS")
                elif price >= self.position["target_price"]:
                    self._exit(price, "TARGET")
        except Exception:
            LOG.exception("Tick processing failed; no new entry will be attempted from this tick")

    def _option_poll_check(self):
        """REST LTP fallback if the option WebSocket stream goes quiet."""
        if not self.position or time.monotonic() - self.last_option_tick <= FEED_STALE_SECONDS:
            return
        if time.monotonic() - self.last_option_poll < 10:
            return
        self.last_option_poll = time.monotonic()
        try:
            price = quote_ltp(self.adapter, self.position["segment"], self.position["security_id"])
            LOG.warning("OPTION FEED STALE — REST LTP fallback %.2f for %s", price, self.position["symbol"])
            if price <= self.position["stop_price"]:
                self._exit(price, "STOP_LOSS_REST_FALLBACK")
            elif price >= self.position["target_price"]:
                self._exit(price, "TARGET_REST_FALLBACK")
        except Exception:
            LOG.exception("Option REST fallback quote failed; position remains open and monitored")

    def _squareoff_check(self):
        if not self.position or time.monotonic() - self.last_squareoff_check < 30:
            return
        now = datetime.now(IST).time()
        if now < dtime(15, 20):
            return
        self.last_squareoff_check = time.monotonic()
        try:
            price = quote_ltp(self.adapter, self.position["segment"], self.position["security_id"])
            self._exit(price, "TIME_SQUARE_OFF")
        except Exception:
            LOG.exception("Square-off quote failed. Position remains flagged open; do not close the app until resolved.")

    def run(self):
        now = datetime.now(IST)
        if not (dtime(9, 10) <= now.time() < dtime(15, 30)):
            raise RuntimeError("Start this supervised session between 09:10 and 15:30 IST on a trading day")
        if self.risk.state.killed:
            raise RuntimeError("Daily kill switch is active; refusing to start")
        if now.time() >= dtime(9, 30) and self.strategy.strategy.high is None:
            self._seed_opening_range(now.date())
        LOG.warning("PAPER ONLY | Live order placement is not implemented in this runner")
        LOG.warning(
            "Limits: capital=₹%.0f risk/trade=₹%.0f daily loss=₹%.0f trades/day=%d deployment=%.0f%% stop=%.0f%% target=%.0f%%",
            settings.capital, settings.risk_per_trade, settings.daily_loss_limit,
            settings.max_trades_per_day, settings.max_deployment_pct * 100,
            settings.stop_loss_pct * 100, settings.target_pct * 100,
        )
        if self.position:
            LOG.warning("RECOVERED PAPER POSITION | %s | qty=%s; subscribing for monitoring", self.position["symbol"], self.position["quantity"])
            self.option_subscription = (MarketFeed.NSE_FNO, self.position["security_id"], MarketFeed.Ticker)
            self.feed.instruments.append(self.option_subscription)

        self.feed_thread = self.feed.start()
        try:
            if not self.connected.wait(timeout=20):
                raise RuntimeError("Dhan WebSocket did not connect within 20 seconds")
            LOG.warning("WebSocket connected; waiting for NIFTY ticks")
            while not self.stop_requested:
                try:
                    kind, payload = self.events.get(timeout=1)
                    if kind == "TICK":
                        self._handle_tick(payload)
                    elif kind == "CONNECTED":
                        LOG.warning("WebSocket connected/reconnected")
                    elif kind == "DISCONNECTED":
                        LOG.error("WebSocket disconnected — entries paused until ticks resume")
                    elif kind == "FEED_ERROR":
                        LOG.error("WebSocket error: %s", payload)
                except queue.Empty:
                    pass

                if self.last_index_tick and time.monotonic() - self.last_index_tick > FEED_STALE_SECONDS:
                    # Strategy receives no ticks; this watchdog blocks entries by refusing signal processing.
                    if not getattr(self, "_stale_logged", False):
                        LOG.error("NIFTY feed stale (>20s). No new entries until fresh ticks arrive.")
                        self._stale_logged = True
                else:
                    self._stale_logged = False
                self._option_poll_check()
                self._squareoff_check()
                if datetime.now(IST).time() >= dtime(15, 30):
                    break
        except KeyboardInterrupt:
            LOG.warning("User requested stop")
        finally:
            try:
                self.feed.close_connection()
            except Exception:
                LOG.exception("Error while closing WebSocket")
            if self.position:
                LOG.error("OPEN PAPER POSITION REMAINS: %s. State saved; restart will recover and monitor it.", self.position["symbol"])
            LOG.warning("PAPER session stopped")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(ROOT / "paper_session.log")],
    )
    PaperSession().run()


if __name__ == "__main__":
    main()
