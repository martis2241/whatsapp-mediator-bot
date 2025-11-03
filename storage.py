import redis
import json
from config import config


class Storage:
    def __init__(self):
        try:
            self.redis = redis.from_url(config.REDIS_URL, decode_responses=True)
            self.redis.ping()
            print("✅ Redis подключен успешно")
            self.use_redis = True
        except (redis.ConnectionError, ValueError):
            print("❌ Redis не доступен. Используем временное хранилище.")
            self.redis = None
            self.use_redis = False
            self.temp_storage = {}

    def _get_key(self, key):
        if self.use_redis:
            return self.redis.get(key)
        else:
            return self.temp_storage.get(key)

    def _set_key(self, key, value):
        if self.use_redis:
            self.redis.set(key, value)
        else:
            self.temp_storage[key] = value

    def create_chat(self, lot_number, buyer_number, seller_number):
        chat_id = f"chat_{lot_number}"

        chat_data = {
            'lot_number': lot_number,
            'buyer': buyer_number,
            'seller': seller_number,
            'status': 'active',
            'buyer_alias': f"Покупатель #{lot_number}",
            'seller_alias': f"Продавец #{lot_number}",
            'messages_count': 0
        }

        self._set_key(chat_id, json.dumps(chat_data))
        self._set_key(f"user_chat:{buyer_number}", chat_id)
        self._set_key(f"user_chat:{seller_number}", chat_id)

        print(f"✅ Создан чат {chat_id}")
        return chat_id

    def get_chat(self, chat_id):
        data = self._get_key(chat_id)
        if data:
            return json.loads(data)
        return None

    def get_user_chat(self, user_number):
        chat_id = self._get_key(f"user_chat:{user_number}")
        if chat_id:
            return self.get_chat(chat_id)
        return None

    def update_chat(self, chat_id, updates):
        chat_data = self.get_chat(chat_id)
        if chat_data:
            chat_data.update(updates)
            self._set_key(chat_id, json.dumps(chat_data))
            return True
        return False

    def set_deal_pending(self, chat_id, initiated_by):
        return self.update_chat(chat_id, {
            'status': 'deal_pending',
            'deal_initiated_by': initiated_by
        })

    def complete_deal(self, chat_id):
        chat_data = self.get_chat(chat_id)
        if chat_data:
            self.update_chat(chat_id, {'status': 'completed'})
            return chat_data['buyer'], chat_data['seller']
        return None, None

    def get_user_role(self, user_number, chat_data):
        if user_number == chat_data['buyer']:
            return 'buyer', chat_data['buyer_alias']
        elif user_number == chat_data['seller']:
            return 'seller', chat_data['seller_alias']
        return None, None


storage = Storage()