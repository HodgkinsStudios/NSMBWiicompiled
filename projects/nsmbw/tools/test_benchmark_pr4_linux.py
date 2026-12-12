#!/usr/bin/env python3
import unittest
from benchmark_pr4_linux import window_summary, comparable
from summarize_present_trace import PRESENT, GUEST

class BenchmarkTests(unittest.TestCase):
    def test_window_and_one_percent_low(self):
        def frame(t, interval):
            fields = dict(t_ns=t, interval_ns=interval, duplicate=0, acquire_ns=1, encode_ns=1,
                          finish_ns=1, submit_ns=1, present_ns=1, total_ns=1, late_ns=0)
            return PRESENT + ' '.join(f'{k}={v}' for k,v in fields.items())
        rows = [frame(10_000_000,10_000_000),frame(20_000_000,10_000_000),frame(40_000_000,20_000_000),frame(80_000_000,40_000_000), GUEST+'t_ns=25000000 scene=6']
        result = window_summary(rows, 10_000_000, 40_000_000)
        self.assertEqual(result['presents'],2)
        self.assertEqual(result['one_percent_low_fps'],50)
        self.assertEqual(result['scene_ids'],[6])
    def test_comparability(self):
        t = dict(window_complete=True,exit_status=0,window={'presents':1,'scene_ids':[6]},settings={'renderer':{'api':'Vulkan'},'initial_video_settings':{'window_width':1280},'final_video_settings':{'window_width':1280}})
        self.assertTrue(comparable([t]*4))
        self.assertFalse(comparable([t]*3))
        self.assertFalse(comparable([t]*3 + [{**t,'exit_status':1}]))
        self.assertFalse(comparable([t]*3 + [{**t,'window':{'presents':1,'scene_ids':[7]}}]))

if __name__=='__main__': unittest.main()
