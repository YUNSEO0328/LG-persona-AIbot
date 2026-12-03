"""추론 강도(OPENAI_REASONING_EFFORT) 설정 테스트. 실제 API 호출 없음.

실행: python -m unittest discover -s tests
"""
import importlib.util
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('RESPONSE_MODE', 'sample')

if importlib.util.find_spec('openai') is None:  # SDK가 없는 환경에서도 입력 구성만 검증
    sdk = types.ModuleType('openai')
    sdk.OpenAI = Mock(side_effect=AssertionError('No network client in tests'))
    sys.modules['openai'] = sdk

from app import web_search  # noqa: E402
from app.knowledge_base import KnowledgeBase  # noqa: E402
from app.openai_provider import DEFAULT_REASONING_EFFORT, OpenAIProvider, read_reasoning_effort  # noqa: E402

ENV_KEYS = ('OPENAI_REASONING_EFFORT', 'OPENAI_SEARCH_REASONING_EFFORT')


class RecordingClient:
    """responses.parse / create 호출의 인자를 기록하고 곧바로 예외를 던진다(응답 구조에 의존하지 않기 위함)."""

    def __init__(self):
        self.calls = []
        self.responses = self

    def parse(self, **kw):
        self.calls.append(('parse', kw))
        raise RuntimeError('stop')

    def create(self, **kw):
        self.calls.append(('create', kw))
        raise RuntimeError('stop')


def env(**values):
    cleaned = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    cleaned.update(values)
    return patch.dict(os.environ, cleaned, clear=True)


def make_provider(client=None):
    return OpenAIProvider(client=client or RecordingClient(), kb=KnowledgeBase(persona_text='Mark', sources={}))


class ReadEffortTests(unittest.TestCase):
    def test_unset_and_blank_use_low(self):
        self.assertEqual(DEFAULT_REASONING_EFFORT, 'low')
        with env():
            self.assertEqual(read_reasoning_effort(), 'low')
        with env(OPENAI_REASONING_EFFORT='  '):
            self.assertEqual(read_reasoning_effort(), 'low')

    def test_default_and_model_mean_no_parameter(self):
        for word in ('default', 'MODEL'):
            with env(OPENAI_REASONING_EFFORT=word):
                self.assertIsNone(read_reasoning_effort())

    def test_explicit_values_are_normalized(self):
        with env(OPENAI_REASONING_EFFORT=' None '):
            self.assertEqual(read_reasoning_effort(), 'none')

    def test_invalid_value_fails_at_startup(self):
        with env(OPENAI_REASONING_EFFORT='fastest'):
            with self.assertRaises(RuntimeError):
                read_reasoning_effort()


class ProviderTests(unittest.TestCase):
    def provider_env(self, **values):
        base = dict(OPENAI_MODEL='test-model', ENABLE_WEB_SEARCH='false')
        base.update(values)
        return env(**base)

    def parse_reasoning(self, p):
        try:
            p._parse('instructions', 'question', object, 10)
        except Exception:
            pass
        return p.client.calls[-1][1].get('reasoning')

    def test_default_sends_low(self):
        with self.provider_env():
            p = make_provider()
            self.assertEqual(self.parse_reasoning(p), {'effort': 'low'})
            self.assertEqual(p.search_reasoning_effort, 'low')

    def test_default_keyword_sends_nothing(self):
        with self.provider_env(OPENAI_REASONING_EFFORT='default'):
            p = make_provider()
            self.assertIsNone(self.parse_reasoning(p))
            self.assertIsNone(p.search_reasoning_effort)

    def test_explicit_value_is_sent(self):
        with self.provider_env(OPENAI_REASONING_EFFORT='medium'):
            self.assertEqual(self.parse_reasoning(make_provider()), {'effort': 'medium'})

    def test_search_value_can_differ(self):
        with self.provider_env(OPENAI_SEARCH_REASONING_EFFORT='medium'):
            p = make_provider()
            self.assertEqual((p.reasoning_effort, p.search_reasoning_effort), ('low', 'medium'))
        with self.provider_env(OPENAI_SEARCH_REASONING_EFFORT='default'):
            p = make_provider()
            self.assertEqual((p.reasoning_effort, p.search_reasoning_effort), ('low', None))

    def test_search_call_receives_effort(self):
        client = RecordingClient()
        try:
            web_search.run_search(client, 'm', 'rules', 'question', 10, 5, reasoning_effort='low')
        except Exception:
            pass
        self.assertEqual(client.calls[-1][1].get('reasoning'), {'effort': 'low'})
        client = RecordingClient()
        try:
            web_search.run_search(client, 'm', 'rules', 'question', 10, 5)
        except Exception:
            pass
        self.assertNotIn('reasoning', client.calls[-1][1])

    def test_provider_built_without_init_still_works(self):
        p = OpenAIProvider.__new__(OpenAIProvider)  # 다른 테스트처럼 __init__ 없이 만든 객체
        self.assertEqual(p.reasoning_effort, 'low')
        self.assertEqual(p.search_reasoning_effort, 'low')


if __name__ == '__main__':
    unittest.main()
