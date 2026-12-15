"""Offline console-token confidentiality checks; no token issuance or DB setup."""
import io
import logging
import socket
import unittest
from unittest.mock import patch

from ops.verify_staff_console import ConsoleTokenCapture,capture_console_tokens,main


class ConsolePreparationTests(unittest.TestCase):
    def setUp(self):
        self.block=patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden'))
        self.block.start();self.addCleanup(self.block.stop)

    def test_real_console_delivery_captured_in_memory_without_output(self):
        from app.services.email_service import EmailService
        from app.core.config import settings
        output=io.StringIO();recipient='synthetic@example.com';secret='synthetic-one-time-token'
        with patch.object(settings,'EMAIL_DELIVERY_MODE','console'),patch.object(settings,'APP_ENV','test'),patch('sys.stdout',output),patch('sys.stderr',output):
            with capture_console_tokens([recipient]) as capture:
                EmailService.send_verification_email(recipient_email=recipient,full_name='Synthetic',verification_token=secret,expires_in_minutes=60)
                self.assertEqual(capture.tokens[recipient],secret)
            self.assertEqual(capture.tokens,{})
        self.assertNotIn(secret,output.getvalue());self.assertNotIn(recipient,output.getvalue())

    def test_existing_handlers_cannot_receive_console_secret(self):
        logger=logging.getLogger('app.services.email_service');buffer=io.StringIO();handler=logging.StreamHandler(buffer)
        logger.addHandler(handler)
        try:
            with capture_console_tokens(['synthetic@example.com']):
                logger.info('Verification %s | token=%s | url=%s | expires=%s','synthetic@example.com','synthetic-secret','synthetic-url',60)
            self.assertEqual(buffer.getvalue(),'');self.assertIn(handler,logger.handlers)
        finally:logger.removeHandler(handler)

    def test_wrong_recipient_is_never_retained(self):
        capture=ConsoleTokenCapture(['expected@example.com'])
        record=logging.LogRecord('app.services.email_service',logging.INFO,'',0,'not formatted',('other@example.com','synthetic-secret','unused',60),None)
        capture.emit(record);self.assertEqual(capture.tokens,{})

    def test_capture_is_cleared_and_logger_restored_after_exception(self):
        logger=logging.getLogger('app.services.email_service');before=(logger.handlers[:],logger.filters[:],logger.level,logger.propagate,logger.disabled)
        with self.assertRaises(RuntimeError):
            with capture_console_tokens(['synthetic@example.com']) as capture:
                capture.tokens['synthetic@example.com']='synthetic-secret'
                raise RuntimeError('synthetic failure')
        self.assertFalse(capture.tokens)
        self.assertEqual(before,(logger.handlers,logger.filters,logger.level,logger.propagate,logger.disabled))

    def test_default_mode_never_connects_or_writes(self):
        with patch('sys.argv',['staff-console']),patch('sys.stdout',new_callable=io.StringIO) as output:
            self.assertEqual(main(),0)
        self.assertIn('PREPARED_NOT_EXECUTED',output.getvalue())


if __name__=='__main__':unittest.main()
