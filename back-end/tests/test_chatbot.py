"""Contrato HTTP do chatbot sem chamada ou cobrança em provedor externo."""
import io
import json
import os
from unittest import TestCase
from unittest.mock import patch

import chatbot
from services import RuleError


class ChatbotTests(TestCase):
    def test_response_api_uses_authorized_context_without_storing_conversation(self):
        response = {'output':[{'type':'message','content':[{'type':'output_text','text':'Há 2 OSs abertas.'}]}]}
        with patch.dict(os.environ, {'CHATBOT_API_KEY':'test-only-key','CHATBOT_MODEL':'test-model'}), \
             patch.object(chatbot, 'urlopen', return_value=io.BytesIO(json.dumps(response).encode())) as call:
            self.assertEqual(chatbot.answer('Quantas OS?', {'osAbertas':2}), 'Há 2 OSs abertas.')
            request = call.call_args.args[0]
            body = json.loads(request.data)
            self.assertFalse(body['store'])
            self.assertEqual(json.loads(body['input'])['dadosAutorizados'], {'osAbertas':2})
            self.assertEqual(request.full_url, 'https://api.openai.com/v1/responses')

    def test_provider_errors_do_not_expose_key_or_internal_details(self):
        with patch.dict(os.environ, {'CHATBOT_API_KEY':'private-test-key','CHATBOT_MODEL':'test-model'}), \
             patch.object(chatbot, 'urlopen', side_effect=ValueError('private-test-key')):
            with self.assertRaises(RuleError) as caught:
                chatbot.answer('Resumo', {})
            self.assertEqual(caught.exception.status, 503)
            self.assertNotIn('private-test-key', str(caught.exception))
