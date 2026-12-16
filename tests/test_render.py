"""字符渲染的测试。"""

import unittest

from folddesigner.contact import contact_map_from_pairs
from folddesigner.render import (
    render_contact_matrix,
    render_conformation,
    render_index_row,
    render_sequence,
)


class ContactMatrixTest(unittest.TestCase):
    def test_marks_each_case(self):
        target = contact_map_from_pairs([(0, 2), (1, 3)])
        current = contact_map_from_pairs([(0, 2), (2, 3)])
        text = render_contact_matrix(current, target, 4)
        rows = text.splitlines()
        # 第 0 行：j=1 是 '.', j=2 命中 '#', j=3 是 '.'
        self.assertIn("#", rows[1])
        # 第 1 行：j=2 '.', j=3 是目标有当前无 'T'
        self.assertIn("T", rows[2])
        # 第 2 行：j=3 是当前有目标无 'x'
        self.assertIn("x", rows[3])

    def test_lower_triangle_is_blank(self):
        text = render_contact_matrix(frozenset(), frozenset(), 3)
        rows = text.splitlines()
        # 数据行从第二行开始，下三角应为空格
        self.assertTrue(rows[1].startswith("  0  "))
        self.assertEqual(rows[2][5], " ")

    def test_legend_present(self):
        text = render_contact_matrix(frozenset(), frozenset(), 3)
        self.assertIn("图例", text)


class ConformationTest(unittest.TestCase):
    def test_renders_all_residues(self):
        positions = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]
        text = render_conformation("HPK", positions, [(0, 2)])
        self.assertIn("0:H 1:P 2:K", text)
        self.assertIn("(0,2)", text)

    def test_no_contacts(self):
        text = render_conformation("HP", [(0.0, 0.0), (1.0, 0.0)])
        self.assertIn("（无）", text)

    def test_rejects_length_mismatch(self):
        with self.assertRaises(ValueError):
            render_conformation("HPK", [(0.0, 0.0), (1.0, 0.0)])

    def test_two_residues_in_one_cell_show_both(self):
        """两个残基挤同一格时并排显示两个字母，并且不提示。

        模块文档一度写成"只显示序号大的那个"，和代码不符；
        这个测试把实际行为钉住。
        """
        text = render_conformation("ABCD", [(0, 0), (1, 0), (1.1, 0.1), (2, 0)])
        self.assertIn("BC", text)
        self.assertNotIn("注意", text)

    def test_three_residues_in_one_cell_warn(self):
        """挤进三个以上才只显示前两个，并在图下给出提示。"""
        text = render_conformation("ABCDE", [(0, 0), (1, 0), (1.1, 0.1), (0.9, -0.1), (2, 0)])
        self.assertIn("BC", text)
        self.assertIn("注意", text)
        self.assertIn("只显示前两个", text)


class SequenceTest(unittest.TestCase):
    def test_broken_positions_marked(self):
        self.assertEqual(render_sequence("HPKR", broken=[1]), " H <P> K  R ")

    def test_highlight_takes_priority(self):
        self.assertEqual(render_sequence("HPKR", broken=[1], highlight=[1]), " H [P] K  R ")

    def test_index_row_aligned(self):
        self.assertEqual(render_index_row(4), " 0  1  2  3 ")


if __name__ == "__main__":
    unittest.main()
