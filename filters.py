import re


class ContactFilter:
    def __init__(self):
        self.patterns = {
            'phone': [
                r'\+?7\s?\(?\d{3}\)?\s?\d{3}[\s-]?\d{2}[\s-]?\d{2}',
                r'\+?\d{1,3}[\s-]?\(?\d{1,4}\)?[\s-]?\d{1,4}[\s-]?\d{1,4}[\s-]?\d{1,4}',
                r'\b\d{3}[\s-]?\d{3}[\s-]?\d{4}\b',
            ],
            'email': [
                r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            ],
            'urls': [
                r'https?://[^\s]+',
                r'www\.[^\s]+',
                r't\.me/[^\s]+',
                r'wa\.me/[^\s]+'
            ]
        }

    def contains_contact_info(self, text):
        if not text:
            return False

        text_lower = text.lower()

        for category, patterns in self.patterns.items():
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    return True

        forbidden_keywords = [
            'номер телефона', 'звоните', 'пишите', 'telegram',
            'whatsapp', 'viber', 'мой номер', 'звони', 'позвони'
        ]
        for keyword in forbidden_keywords:
            if keyword in text_lower:
                return True

        return False

    def filter_message(self, message):
        return self.contains_contact_info(message)


contact_filter = ContactFilter()