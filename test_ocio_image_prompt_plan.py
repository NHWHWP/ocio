import json
import unittest

from ocio_errors import RelayError
from ocio_image_prompt_plan import parse_supplier_plan, planning_instruction


class PromptPlanTests(unittest.TestCase):
    def test_instruction_identifies_batch_and_embeds_description_as_json(self):
        description = '달빛 아래 "정원"'
        instruction = planning_instruction(description, 2, start=3, total=7)
        self.assertIn('images 4 through 5 of 7', instruction)
        self.assertTrue(instruction.endswith(json.dumps(description, ensure_ascii=False)))

    def test_parses_two_distinct_prompts(self):
        prompts = ['A quiet garden under moonlight.', 'A sunlit path lined with flowers.']
        answer = f'```json\n{json.dumps(prompts)}\n```'
        self.assertEqual(parse_supplier_plan(answer, 2), prompts)

    def test_rejects_repeated_prompts_and_wrong_count(self):
        duplicates = json.dumps(['A quiet garden under moonlight.', 'a quiet garden under moonlight!'])
        with self.assertRaisesRegex(RelayError, 'DUPLICATE_SUPPLIER_IMAGE_PROMPT'):
            parse_supplier_plan(duplicates, 2)
        with self.assertRaisesRegex(RelayError, 'INVALID_SUPPLIER_IMAGE_PLAN'):
            parse_supplier_plan(duplicates, 3)
