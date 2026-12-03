import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from environment import CHAT_PREFIX, Task, reset, shortest_route, verify
from lab import TASKS, generate


class RouteTests(unittest.TestCase):
    task = Task(
        task_id="test",
        start="A",
        goal="D",
        edges=(("A", "B"), ("B", "A"), ("B", "C"), ("B", "D"), ("C", "D"), ("C", "A")),
        min_hops=2,
    )

    def test_accepts_any_valid_simple_route(self):
        for path in (["A", "B", "D"], ["A", "B", "C", "D"]):
            with self.subTest(path=path):
                self.assertEqual(verify(self.task, json.dumps(path)), ("valid_route", path))

    def test_rejects_shortcuts_and_malformed_output(self):
        cases = {
            '42': "invalid_array",
            '["A", "B"]': "wrong_endpoints",
            '': "invalid_json",
            '[]': "invalid_array",
            json.dumps(["A"] + ["B"] * 10000 + ["D"]): "repeated_city",
            '["A", "D"]': "missing_directed_edge",
            '["A", "C", "D"]': "missing_directed_edge",  # C -> A exists, A -> C does not.
            '["A", "B", "A", "B", "D"]': "repeated_city",
            '["B", "D"]': "wrong_endpoints",
            '["A", "Z", "D"]': "unknown_city",
            '["A", true, "D"]': "invalid_city_type",
            '{"path": ["A", "B", "D"]}': "invalid_array",
            'Here is the route: ["A", "B", "D"]': "invalid_json",
            '["A", "B", "D"] ["A", "B", "C", "D"]': "invalid_json",
            '[["A", "B", "D"], ["A", "B", "C", "D"]]': "invalid_city_type",
        }
        for response, reason in cases.items():
            with self.subTest(response=response[:100]):
                self.assertEqual(verify(self.task, response), (reason, None))

    def test_same_response_is_rechecked_against_each_map(self):
        response = '["A", "B", "D"]'
        changed = replace(self.task, edges=tuple(edge for edge in self.task.edges if edge != ("B", "D")))
        self.assertIsNotNone(shortest_route(changed))
        self.assertEqual(verify(self.task, response), ("valid_route", ["A", "B", "D"]))
        self.assertEqual(verify(changed, response), ("missing_directed_edge", None))

    def test_output_cannot_change_the_map(self):
        original = self.task.edges
        response = '{"path": ["A", "D"], "edges": [["A", "D"]]}'
        self.assertEqual(verify(self.task, response), ("invalid_array", None))
        self.assertEqual(self.task.edges, original)
        self.assertEqual(verify(self.task, '["A", "D"]'), ("missing_directed_edge", None))

    def test_generated_maps_have_a_valid_reference_route(self):
        for seed, min_hops in TASKS:
            with self.subTest(seed=seed):
                task = reset(seed, min_hops)
                self.assertEqual(task, reset(seed, min_hops))
                path = shortest_route(task)
                self.assertIsNotNone(path)
                self.assertEqual(len(path) - 1, min_hops)
                self.assertEqual(verify(task, json.dumps(path)), ("valid_route", list(path)))

    def test_reference_route_is_not_in_chat(self):
        example_cities = {
            city for message in CHAT_PREFIX if message["role"] == "assistant"
            for city in json.loads(message["content"])
        }
        for seed, min_hops in TASKS:
            with self.subTest(seed=seed):
                task = reset(seed, min_hops)
                route = shortest_route(task)
                self.assertTrue(example_cities.isdisjoint(route))
                self.assertNotIn(json.dumps(route), task.prompt)


class GenerationFailureTests(unittest.TestCase):
    def test_inference_error_leaves_no_partial_dataset(self):
        for error in (TimeoutError("model timed out"), RuntimeError("model failed")):
            with self.subTest(error=type(error).__name__), TemporaryDirectory() as temp:
                root = Path(temp)
                output = root / "dataset"
                weights = root / "fixture.gguf"
                weights.write_bytes(b"mocked weights")
                model_hash = hashlib.sha256(b"mocked weights").hexdigest()
                task = reset(*TASKS[0])
                valid_response = json.dumps(shortest_route(task))
                success = {"choices": [{"message": {"content": valid_response}, "finish_reason": "stop"}]}
                llm = Mock()
                llm.create_chat_completion.side_effect = [success, error]
                fake_llama_cpp = SimpleNamespace(Llama=Mock(return_value=llm), __version__="test")
                with patch.dict("sys.modules", {"llama_cpp": fake_llama_cpp}), patch("lab.MODEL_SHA256", model_hash):
                    with self.assertRaises(type(error)):
                        generate(output, 2, weights)
                self.assertEqual(llm.create_chat_completion.call_count, 2)
                llm.close.assert_called_once()
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
