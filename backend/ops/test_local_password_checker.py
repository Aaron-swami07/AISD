import io
import json
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from ops.check_staff_password_locally import policy_codes,network_disabled,main


class LocalPasswordCheckerTests(unittest.TestCase):
    def test_valid_secret_uses_the_actual_staff_validator(self):
        with network_disabled():self.assertEqual(policy_codes('Synthetic-check-password-123','Synthetic-check-password-123'),[])

    def test_owner_requested_nine_character_boundary(self):
        with network_disabled():
            self.assertIn('STAFF_PASSWORD_TOO_SHORT',policy_codes('Abcde123','Abcde123'))
            self.assertEqual(policy_codes('Abcdef123','Abcdef123'),[])
            self.assertEqual(policy_codes('Abcdefgh1234','Abcdefgh1234'),[])

    def test_each_rule_has_a_fixed_code_not_input(self):
        for secret,code in [('Short123','STAFF_PASSWORD_TOO_SHORT'),('A9'+'x'*127,'PASSWORD_TOO_LONG'),('1234567890123456','PASSWORD_LETTER_REQUIRED'),('OnlyLettersForTesting','PASSWORD_NUMBER_REQUIRED'),(' '*18,'PASSWORD_BLANK')]:
            with self.subTest(code=code),network_disabled():
                codes=policy_codes(secret,secret)
                self.assertIn(code,codes);self.assertNotIn(secret,json.dumps(codes))

    def test_confirmation_mismatch_is_not_strength_failure(self):
        self.assertEqual(policy_codes('Synthetic-one-12345','Synthetic-other-12345'),['PASSWORD_CONFIRMATION_MISMATCH'])

    def test_network_guard_rejects_and_restores_connections(self):
        original=socket.create_connection
        with network_disabled():
            with self.assertRaises(RuntimeError):socket.create_connection(('127.0.0.1',3306))
        self.assertIs(socket.create_connection,original)

    def test_noninteractive_mode_never_prompts(self):
        with patch('sys.argv',['checker','--check']),patch('sys.stdin.isatty',return_value=False),patch('getpass.getpass') as prompt,patch('sys.stdout',new_callable=io.StringIO):
            self.assertEqual(main(),2);prompt.assert_not_called()

    def test_full_local_check_does_not_write_secret_values(self):
        secret='Synthetic-only-password-12345';captured={}
        def save(_path,value,**_kwargs):captured['result']=value
        with patch('sys.argv',['checker','--check']),patch('sys.stdin.isatty',return_value=True),patch('getpass.getpass',return_value=secret),patch.object(Path,'write_text',new=save),patch('sys.stdout',new_callable=io.StringIO) as output:
            self.assertEqual(main(),0)
            self.assertNotIn(secret,output.getvalue()+captured['result'])
        result=json.loads(captured['result'])
        self.assertEqual(result['database_writes'],0);self.assertFalse(result['initializer_invoked'])
        self.assertFalse(result['credentials_saved'])


if __name__=='__main__':unittest.main()
