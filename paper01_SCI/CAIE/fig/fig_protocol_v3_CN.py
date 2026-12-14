# -*- coding: utf-8 -*-
"""评价开销–次数（v3 中文版），输出 fig_protocol_v3_CN。

数据与 fig_protocol_CN.py 相同，读 pdcs_new/output（由 _style.OUTPUT 默认指向）。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _style import save as _save  # noqa: E402
import fig_protocol_CN as src  # noqa: E402


def main() -> None:
    src.save = lambda fig, stem, **kw: _save(fig, "fig_protocol_v3_CN", **kw)
    src.main()


if __name__ == "__main__":
    main()
