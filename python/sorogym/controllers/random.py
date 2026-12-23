# Adapted from SoftZoo, algorithms/controllers/random.py (class Random;
# https://github.com/zswang666/softzoo, commit 97919c4).
# Copyright (c) 2023 Johnson, Tsun Hsuan, Wang
#
# MIT License
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# Changed for SoRoGym: no PyTorch base class and no update(grad); it samples the
# action space it is given instead of holding the environment; called with the time,
# like the sine controllers.
"""Random controller: a uniform sample of the action space each cycle (a baseline)."""

from __future__ import annotations


class RandomController:
    def __init__(self, action_space):
        self.action_space = action_space

    def reset(self) -> None:
        pass

    def __call__(self, time: float):
        return self.action_space.sample()
