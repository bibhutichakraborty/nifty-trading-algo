import requests
class TelegramNotifier:
    def __init__(self,token='',chat_id=''): self.token=token; self.chat_id=chat_id
    def send(self,message):
        if not self.token or not self.chat_id: return False
        # Never pass credentials into message text or logs.
        r=requests.post(f'https://api.telegram.org/bot{self.token}/sendMessage',json={'chat_id':self.chat_id,'text':message[:3500]},timeout=10); r.raise_for_status(); return True
