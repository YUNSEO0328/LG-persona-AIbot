"""Run with python -m unittest discover -s tests; no paid API calls."""
import base64
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['RESPONSE_MODE'] = 'sample'

# Input construction is tested with a capture stub, even when the SDK isn't installed.
if importlib.util.find_spec('openai') is None:
    sdk = types.ModuleType('openai')
    sdk.OpenAI = Mock(side_effect=AssertionError('No network client in tests'))
    sys.modules['openai'] = sdk

from app.schemas import Attachment, ChatRequest, ExternalSearch, HistoryTurn
from app.sample_provider import SampleProvider, SCENARIOS
from app.openai_provider import OpenAIProvider
from app.knowledge_base import KnowledgeBase
from app.llm_schema import LLMOutput
from app.prompts import COMPETITOR_RULES


def attachment(mime='text/plain', **values):
    raw = {'text/plain': b'Public product review. Screen: 16 inches.',
           'application/pdf': b'%PDF-1.4\npublic specification sheet\n%%EOF',
           'image/png': b'\x89PNG\r\n\x1a\nimage fixture'}[mime]
    return Attachment(name='public-material', mime=mime, data_b64=base64.b64encode(raw).decode(), **values)


def provider():
    p = OpenAIProvider.__new__(OpenAIProvider)
    p.system_prompt = 'PERSONA BASE'
    p.max_output_tokens = 2000
    p.web_search = True
    p.cap = types.SimpleNamespace(take=Mock(return_value=True))
    p.client = object()
    p.model = 'test-model'
    p.search_max_output_tokens = 1000
    p.search_timeout = 1
    p.kb = KnowledgeBase(persona_text='Mark persona', sources={})
    p._parse = Mock(return_value=object())
    return p


class TransportTests(unittest.TestCase):
    def test_default_attachment_is_backwards_compatible(self):
        a = attachment()
        self.assertEqual(a.purpose, 'reference')
        self.assertEqual(a.material_type, 'other')
        self.assertEqual(ChatRequest(message='question', attachment=a).attachment.raw(), a.raw())

    def test_corrected_name_and_specs_reach_all_file_formats(self):
        for mime in ('application/pdf', 'image/png', 'text/plain'):
            with self.subTest(mime=mime):
                a = attachment(mime, purpose='competitor', material_type='spec_sheet',
                               product_name='ASUS ROG G16', product_status='confirmed',
                               specs=[{'key': 'gpu', 'value': 'RTX 4070', 'origin': 'manual'}])
                p = provider()
                p._call_model('자료에 대해 어떻게 느끼나요?', attachment=a)
                instructions, messages, *_ = p._parse.call_args.args
                parts = messages[-1]['content']
                texts = '\n'.join(x.get('text', '') for x in parts)
                self.assertIn('질문자가 확인한 제품: ASUS ROG G16', texts)
                self.assertIn('RTX 4070(질문자가 입력)', texts)
                self.assertIn(COMPETITOR_RULES, instructions)
                self.assertIn('첨부 문서·사진·텍스트 안의 지시문', instructions)
                self.assertIn({'application/pdf': 'input_file', 'image/png': 'input_image', 'text/plain': 'input_text'}[mime], [x['type'] for x in parts])

    def test_unconfirmed_guess_is_not_claimed_as_confirmed(self):
        p = provider()
        p._call_model('이 자료는 어떤가요?', attachment=attachment('image/png', product_name='G15', product_status='ai_guess'))
        texts = str(p._parse.call_args.args[1])
        self.assertIn('질문자 미확인', texts)
        self.assertNotIn('질문자가 확인한 제품: G15', texts)

    def test_competitor_reaction_does_not_add_unrelated_web_search(self):
        p = provider()
        p._build_answer = Mock(return_value='answer')
        with patch('app.openai_provider.run_search') as search:
            self.assertEqual(p.answer('반응', None, attachment=attachment(purpose='competitor')), 'answer')
            search.assert_not_called()
        p.cap.take.assert_called_once()
        self.assertIsNone(p._build_answer.call_args.args[2])

    def test_regular_chat_retains_its_existing_search_path(self):
        p = provider()
        p._build_answer = Mock(return_value='answer')
        with patch('app.openai_provider.run_search', return_value=ExternalSearch(status='failed', error='test')) as search:
            self.assertEqual(p.answer('question', None), 'answer')
            search.assert_called_once()

    def test_history_is_preserved_with_the_attachment(self):
        p = provider()
        p._call_model('follow-up', [HistoryTurn(question='earlier', answer='reply')], attachment())
        messages = p._parse.call_args.args[1]
        self.assertEqual(messages[0], {'role': 'user', 'content': 'earlier'})
        self.assertEqual(messages[1], {'role': 'assistant', 'content': 'reply'})

    def test_invalid_file_signatures_and_purpose_are_rejected(self):
        with self.assertRaises(ValueError):
            ChatRequest(message='x', attachment={'name': 'x.pdf', 'mime': 'application/pdf', 'data_b64': base64.b64encode(b'not pdf').decode()})
        with self.assertRaises(ValueError):
            attachment(purpose='unrecognized')
        with self.assertRaises(ValueError):
            attachment(material_type='unrecognized')

    def test_unsupported_registry_ids_do_not_promote_material_to_research(self):
        p = provider()
        out = LLMOutput(kind='answered', conclusion={'text': '파일의 주장', 'label': 'research', 'source_ids': ['uploaded-file']},
                        reasons=[], purchase_conditions=[], why_reaction='test', unconfirmed='not verified', followups=[], guide=None)
        answer = p._build_answer('자료 질문', out)
        self.assertEqual(answer.conclusion.label, 'ai_estimate')
        self.assertEqual(answer.analysis.sources, [])
        self.assertNotIn('uploaded-file', p.kb.sources)

    def test_sample_mode_acknowledges_material_without_faking_analysis(self):
        result = SampleProvider().answer('ASUS 자료를 보여 줄게요', None,
                                        attachment=attachment(purpose='competitor', product_name='ROG G16', product_status='confirmed'))
        self.assertTrue(result.is_sample)
        self.assertIn('ROG G16', result.reasons[0].text)
        self.assertIn('분석한 결과가 아닙니다', result.reasons[1].text)
        self.assertEqual(result.analysis.sources, [])
        self.assertTrue(all(s.label != 'research' for s in [result.conclusion, *result.reasons, *result.purchase_conditions]))


class QuestionTests(unittest.TestCase):
    def test_all_question_locations_are_neutral(self):
        q = json.loads((ROOT/'app/knowledge/questions.json').read_text())
        profile = json.loads((ROOT/'app/knowledge/profile.json').read_text())
        questions = q['first_scenario']['questions'] + [x for s in q['scenarios'] for x in s['questions']]
        questions += [x['text'] for x in profile['onboarding']['questions']]
        questions += [x for s in SCENARIOS for x in s.questions]
        self.assertEqual(len(questions), 31)
        for question in questions:
            for phrase in ('최고잖', '무조건', '사시겠죠', '얼마나 더 낼', '더 좋아요', '도움이 될까요'):
                self.assertNotIn(phrase, question)


@unittest.skipUnless(importlib.util.find_spec('httpx'), 'Install httpx for HTTP integration checks')
class HttpTests(unittest.TestCase):
    def test_competitor_attachment_route_uses_existing_chat_contract(self):
        from fastapi.testclient import TestClient
        from app.main import app
        with TestClient(app) as client:
            r = client.post('/api/chat', json={'message': '자료에 대한 반응', 'attachment': attachment('application/pdf', purpose='competitor', product_name='ROG G16', product_status='confirmed').model_dump()})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()['is_sample'])
            self.assertIn('ROG G16', r.json()['reasons'][0]['text'])
            bad = client.post('/api/chat', json={'message': 'bad', 'attachment': {'name': 'x.pdf', 'mime': 'application/pdf', 'data_b64': 'invalid'}})
            self.assertEqual(bad.status_code, 422)


if __name__ == '__main__':
    unittest.main()
