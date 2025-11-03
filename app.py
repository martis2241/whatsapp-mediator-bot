from flask import Flask, request, jsonify
import requests
import json
import time
from config import config
from storage import storage
from filters import contact_filter

app = Flask(__name__)


class GreenAPI:
    def __init__(self):
        self.instance_id = config.GREEN_API_INSTANCE_ID
        self.token = config.GREEN_API_TOKEN
        self.base_url = f"https://api.green-api.com/waInstance{self.instance_id}"
        print(f"✅ GreenAPI инициализирован")

    def send_message(self, chat_id, message):
        try:
            url = f"{self.base_url}/sendMessage/{self.token}"
            payload = {
                "chatId": chat_id,
                "message": message
            }
            print(f"📤 Отправка сообщения для {chat_id}")
            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            print(f"❌ Ошибка отправки: {e}")
            return {'error': str(e)}

    def send_buttons(self, chat_id, message, buttons):
        try:
            url = f"{self.base_url}/sendButtons/{self.token}"

            formatted_buttons = []
            for i, button in enumerate(buttons, 1):
                formatted_buttons.append({
                    "buttonId": f"btn{i}",
                    "buttonText": button
                })

            payload = {
                "chatId": chat_id,
                "message": message,
                "buttons": formatted_buttons
            }

            response = requests.post(url, json=payload, timeout=10)
            return response.json()
        except Exception as e:
            print(f"❌ Ошибка отправки кнопок: {e}")
            return {'error': str(e)}


green_api = GreenAPI()


class BotManager:
    def __init__(self):
        self.storage = storage
        self.filter = contact_filter
        self.api = green_api
        print("✅ BotManager запущен")

    def handle_incoming_message(self, webhook_data):
        try:
            print(f"📨 Получен webhook")

            message_data = webhook_data['body']
            message_type = message_data['type']

            if message_type == 'incomingMessageReceived':
                return self._process_message(message_data)
            else:
                return jsonify({'status': 'ignored'})

        except Exception as e:
            print(f"❌ Ошибка: {e}")
            return jsonify({'status': 'error', 'message': str(e)})

    def _process_message(self, message_data):
        try:
            sender_number = message_data['senderData']['chatId']
            message_text = message_data['messageData']['textMessageData']['textMessage']

            print(f"👤 Сообщение от {sender_number}: {message_text}")

            chat_data = self.storage.get_user_chat(sender_number)

            if not chat_data:
                return self._handle_new_chat(sender_number, message_text)
            else:
                return self._handle_existing_chat(sender_number, message_text, chat_data)
        except Exception as e:
            print(f"❌ Ошибка обработки: {e}")
            return jsonify({'status': 'error'})

    def _handle_new_chat(self, sender_number, message_text):
        if message_text.startswith('Лот ') or message_text.startswith('лот '):
            try:
                lot_number = message_text.split()[1]
                print(f"🆕 Создание чата для лота {lot_number}")

                seller_number = self._get_seller_for_lot(lot_number)

                if seller_number:
                    chat_id = self.storage.create_chat(lot_number, sender_number, seller_number)
                    chat_data = self.storage.get_chat(chat_id)

                    self._notify_chat_start(chat_data)

                    return jsonify({'status': 'chat_created'})
                else:
                    error_msg = "❌ Продавец не найден. Укажите ADMIN_NUMBER в настройках."
                    self.api.send_message(sender_number, error_msg)
                    return jsonify({'status': 'seller_not_found'})
            except IndexError:
                error_msg = "❌ Неверный формат. Используйте: 'Лот 123'"
                self.api.send_message(sender_number, error_msg)
                return jsonify({'status': 'invalid_format'})
        else:
            welcome_message = (
                "🤖 Добро пожаловать в Анонимный чат-посредник!\n\n"
                "Чтобы начать переговоры, отправьте номер лота:\n"
                "`Лот 123`\n\n"
                "После этого бот создаст анонимный чат с продавцом."
            )
            self.api.send_message(sender_number, welcome_message)
            return jsonify({'status': 'welcome_sent'})

    def _handle_existing_chat(self, sender_number, message_text, chat_data):
        user_role, user_alias = self.storage.get_user_role(sender_number, chat_data)

        if not user_role:
            return jsonify({'status': 'user_not_in_chat'})

        print(f"💬 Сообщение в чате {chat_data['lot_number']} от {user_role}")

        if message_text.startswith('/'):
            return self._handle_command(sender_number, message_text, chat_data, user_role)

        if self.filter.filter_message(message_text):
            warning_message = (
                "⚠️ Обмен контактами запрещен\n\n"
                "Вы пытаетесь отправить контактную информацию. "
                "Это запрещено до завершения сделки.\n\n"
                "Для завершения переговоров используйте команду /deal"
            )
            self.api.send_message(sender_number, warning_message)
            print(f"🚫 Заблокировано сообщение с контактами")
            return jsonify({'status': 'contact_blocked'})

        return self._forward_message(sender_number, message_text, chat_data, user_role, user_alias)

    def _handle_command(self, sender_number, command, chat_data, user_role):
        if command == '/deal':
            return self._initiate_deal(sender_number, chat_data, user_role)
        elif command == '/help':
            help_message = (
                "📋 Доступные команды:\n\n"
                "/deal - Завершить переговоры и обменяться контактами\n"
                "/help - Показать справку\n\n"
                "⚠️ Обмен контактами запрещен!"
            )
            self.api.send_message(sender_number, help_message)
            return jsonify({'status': 'help_sent'})
        else:
            self.api.send_message(sender_number, "❌ Неизвестная команда. Используйте /help")
            return jsonify({'status': 'unknown_command'})

    def _initiate_deal(self, sender_number, chat_data, user_role):
        chat_id = f"chat_{chat_data['lot_number']}"

        if chat_data['status'] == 'deal_pending':
            self.api.send_message(sender_number, "✅ Подтверждение получено! Обмениваем контактами...")
            self._complete_deal(chat_id)
        else:
            self.storage.set_deal_pending(chat_id, sender_number)

            recipient = chat_data['buyer'] if user_role == 'seller' else chat_data['seller']

            deal_message = (
                f"🤝 Предложение завершить сделку\n\n"
                f"{user_role.capitalize()} предлагает завершить переговоры.\n\n"
                f"Для подтверждения отправьте:\n"
                f"`/deal`\n\n"
                f"После этого бот обменяет контакты."
            )

            self.api.send_message(recipient, deal_message)
            self.api.send_message(sender_number, "✅ Запрос отправлен второй стороне!")

        return jsonify({'status': 'deal_initiated'})

    def _complete_deal(self, chat_id):
        buyer_number, seller_number = self.storage.complete_deal(chat_id)

        if buyer_number and seller_number:
            buyer_contact_msg = f"📞 Контакт продавца: {seller_number}"
            seller_contact_msg = f"📞 Контакт покупателя: {buyer_number}"

            self.api.send_message(buyer_number, buyer_contact_msg)
            self.api.send_message(seller_number, seller_contact_msg)

            completion_msg = "🎉 Сделка завершена! Контакты обменяны. Спасибо!"

            self.api.send_message(buyer_number, completion_msg)
            self.api.send_message(seller_number, completion_msg)

            print(f"✅ Сделка завершена для чата {chat_id}")
            return True

        return False

    def _forward_message(self, sender_number, message_text, chat_data, user_role, user_alias):
        if user_role == 'buyer':
            recipient = chat_data['seller']
            display_name = chat_data['buyer_alias']
        else:
            recipient = chat_data['buyer']
            display_name = chat_data['seller_alias']

        forwarded_message = f"💬 {display_name}:\n{message_text}"

        self.api.send_message(recipient, forwarded_message)
        self.api.send_message(sender_number, "✅ Сообщение доставлено")

        print(f"📨 Переслано сообщение от {user_role}")
        return jsonify({'status': 'message_forwarded'})

    def _notify_chat_start(self, chat_data):
        buyer_message = (
            f"🤝 Анонимный чат создан!\n\n"
            f"Лот: {chat_data['lot_number']}\n"
            f"Ваш псевдоним: {chat_data['buyer_alias']}\n"
            f"Продавец: {chat_data['seller_alias']}\n\n"
            f"💡 Общайтесь анонимно. Бот пересылает сообщения.\n\n"
            f"⚠️ Обмен контактами запрещен!\n"
            f"Для завершения используйте /deal"
        )

        seller_message = (
            f"🤝 Новый покупатель для лота {chat_data['lot_number']}!\n\n"
            f"Покупатель: {chat_data['buyer_alias']}\n"
            f"Ваш псевдоним: {chat_data['seller_alias']}\n\n"
            f"💡 Общайтесь анонимно. Бот пересылает сообщения.\n\n"
            f"⚠️ Обмен контактами запрещен!\n"
            f"Для завершения используйте /deal"
        )

        self.api.send_message(chat_data['buyer'], buyer_message)
        self.api.send_message(chat_data['seller'], seller_message)

        print(f"✅ Уведомления отправлены")

    def _get_seller_for_lot(self, lot_number):
        if config.ADMIN_NUMBER:
            return config.ADMIN_NUMBER
        else:
            print("⚠️ ADMIN_NUMBER не указан")
            return None


bot_manager = BotManager()


@app.route('/webhook', methods=['POST'])
def webhook():
    return bot_manager.handle_incoming_message(request.json)


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'service': 'whatsapp-mediator-bot',
        'redis_connected': storage.use_redis
    })


@app.route('/test', methods=['GET'])
def test():
    return jsonify({
        'message': 'WhatsApp Mediator Bot is running!',
        'config': {
            'instance_id_set': bool(config.GREEN_API_INSTANCE_ID),
            'token_set': bool(config.GREEN_API_TOKEN),
            'admin_number_set': bool(config.ADMIN_NUMBER)
        }
    })


if __name__ == '__main__':
    print("🚀 Запуск WhatsApp Mediator Bot...")
    app.run(host='0.0.0.0', port=5000, debug=False)