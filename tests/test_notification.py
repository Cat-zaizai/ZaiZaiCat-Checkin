#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通知最低推送级别过滤测试"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from notification import (  # noqa: E402
    NotificationManager,
    NotificationSeverity,
    send_notification,
    severity_from_counts,
)


def build_manager(file_config=None, env=None):
    """构造不读取本地配置文件、不受外部环境变量影响的推送管理器"""
    with mock.patch.object(NotificationManager, '_load_config_from_file',
                           return_value=file_config or {}), \
            mock.patch.dict(os.environ, env or {}, clear=True):
        return NotificationManager()


class MinSeverityConfigTest(unittest.TestCase):

    def test_default_is_info(self):
        self.assertEqual(build_manager().min_severity, NotificationSeverity.INFO)

    def test_file_config(self):
        manager = build_manager({'notify': {'min_severity': 'warning'}})
        self.assertEqual(manager.min_severity, NotificationSeverity.WARNING)

    def test_env_config(self):
        manager = build_manager(env={'NOTIFY_MIN_SEVERITY': 'error'})
        self.assertEqual(manager.min_severity, NotificationSeverity.ERROR)

    def test_file_takes_precedence_over_env(self):
        manager = build_manager({'notify': {'min_severity': 'error'}},
                                {'NOTIFY_MIN_SEVERITY': 'warning'})
        self.assertEqual(manager.min_severity, NotificationSeverity.ERROR)

    def test_case_and_warn_alias(self):
        self.assertEqual(build_manager(env={'NOTIFY_MIN_SEVERITY': ' WARN '}).min_severity,
                         NotificationSeverity.WARNING)
        self.assertEqual(build_manager(env={'NOTIFY_MIN_SEVERITY': 'Off'}).min_severity,
                         NotificationSeverity.OFF)

    def test_invalid_value_falls_back_to_info(self):
        with self.assertLogs('NotificationManager', level='WARNING'):
            manager = build_manager({'notify': {'min_severity': 'verbose'}})
        self.assertEqual(manager.min_severity, NotificationSeverity.INFO)


class ShouldSendTest(unittest.TestCase):

    def test_threshold(self):
        expected = {
            'info': {'info': True, 'warning': True, 'error': True},
            'warning': {'info': False, 'warning': True, 'error': True},
            'error': {'info': False, 'warning': False, 'error': True},
        }
        for min_severity, cases in expected.items():
            manager = build_manager(env={'NOTIFY_MIN_SEVERITY': min_severity})
            for severity, should in cases.items():
                with self.subTest(min_severity=min_severity, severity=severity):
                    self.assertEqual(manager.should_send(severity), should)

    def test_unlabeled_always_sent(self):
        manager = build_manager(env={'NOTIFY_MIN_SEVERITY': 'error'})
        self.assertTrue(manager.should_send(None))

    def test_unknown_severity_sent(self):
        manager = build_manager(env={'NOTIFY_MIN_SEVERITY': 'error'})
        with self.assertLogs('NotificationManager', level='WARNING'):
            self.assertTrue(manager.should_send('fatal'))

    def test_off_suppresses_everything(self):
        manager = build_manager(env={'NOTIFY_MIN_SEVERITY': 'off'})
        for severity in (None, 'info', 'warning', 'error'):
            with self.subTest(severity=severity):
                self.assertFalse(manager.should_send(severity))


class SendFilterTest(unittest.TestCase):

    def setUp(self):
        self.manager = build_manager({'notify': {'min_severity': 'warning'},
                                      'bark': {'push': 'test-key'}})
        patcher = mock.patch.object(self.manager, 'send_bark_notification')
        self.bark = patcher.start()
        self.addCleanup(patcher.stop)

    def test_below_threshold_skipped(self):
        self.manager.send('标题', '内容', severity=NotificationSeverity.INFO)
        self.bark.assert_not_called()

    def test_at_threshold_sent_with_bark_args_unchanged(self):
        self.manager.send('标题', '内容', level='timeSensitive', sound='alarm',
                          severity=NotificationSeverity.WARNING)
        self.bark.assert_called_once_with('标题', '内容', 10, 'timeSensitive', 'alarm', None, None)

    def test_unlabeled_sent(self):
        self.manager.send('标题', '内容')
        self.bark.assert_called_once()

    def test_module_helper_forwards_severity(self):
        with mock.patch('notification.notification_manager', self.manager):
            send_notification('标题', '内容', severity=NotificationSeverity.INFO)
            self.bark.assert_not_called()
            send_notification('标题', '内容', severity=NotificationSeverity.ERROR)
            self.bark.assert_called_once()


class SeverityFromCountsTest(unittest.TestCase):

    def test_mapping(self):
        self.assertEqual(severity_from_counts(3, 3), NotificationSeverity.INFO)
        self.assertEqual(severity_from_counts(1, 3), NotificationSeverity.WARNING)
        self.assertEqual(severity_from_counts(0, 3), NotificationSeverity.ERROR)
        self.assertEqual(severity_from_counts(1, 1), NotificationSeverity.INFO)
        self.assertEqual(severity_from_counts(0, 1), NotificationSeverity.ERROR)
        self.assertEqual(severity_from_counts(0, 0), NotificationSeverity.ERROR)


if __name__ == '__main__':
    unittest.main()
