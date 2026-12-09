from io import BytesIO
import json

from stack_indent.protocol import FRAME_MAX, decode
from stack_indent.workload import commands, write
from support import Station


class TestWire(Station):
    def test_full_frame_with_overlong_and_following_command(self):
        # TRAP-58
        ping = b'{"op":"ping"}'
        full = ping + b' ' * (FRAME_MAX-len(ping))
        reply = self.cli(b'\n'.join([full,full+b' ',ping])).stdout.splitlines()
        actual = [json.loads(row) for row in reply]
        self.assertEqual(actual,[{'ok':True,'state':'ready'},{'ok':False,'error':'oversize'},{'ok':True,'state':'ready'}])

    def test_bad_utf8_then_legal(self):
        # TRAP-56
        data = b'{"op":"ping","remark":"\xe4\xb8"}\n{"op":"inventory"}\n'
        reply = [json.loads(row) for row in self.cli(data).stdout.splitlines()]
        self.assertEqual(reply,[{'ok':False,'error':'invalid_json'},{'ok':True,'anvils':[]}])

    def test_bounded_reader_accepts_eof_when_no_lf(self):
        ping = b'{"op":"ping"}'
        padded = ping + b' ' * (FRAME_MAX-len(ping))
        self.assertEqual(list(decode(BytesIO(padded))),[({'op':'ping'},None)])
        self.assertEqual(list(decode(BytesIO(padded+b' '))),[(None,'oversize')])

    def test_malformed_frame_next_to_shift_command_is_recoverable(self):
        data = b'null\n{"op":[]}\n{"op":"inspect"}\n{"op":"ping","note":NaN}\n{"op":"ping"}'
        result = self.cli(data)
        self.assertFalse(result.stderr)
        expected = [json.loads(row).get('error') for row in result.stdout.splitlines()]
        self.assertEqual(expected,['invalid_command','unknown_command','missing_field','invalid_json',None])

    def test_real_workload_small_scale_visits_every_normal_operation(self):
        documents = list(commands(288))
        self.assertEqual(len(documents[0]['press']) + len(documents[0]['release']),288)
        run = self.cli(documents)
        rows = [json.loads(doc) for doc in run.stdout.splitlines()]
        self.assertTrue(all(item['ok'] for item in rows))
        self.assertEqual(rows[4]['state'],'sealed')
        self.assertEqual(rows[5]['publication']['adopted']['anvil'],'depth-stop')
        self.assertEqual(len(rows[6]['results']),2)

    def test_workload_max_byte_framing_keeps_the_whole_remainder(self):
        stream = BytesIO()
        write(stream,256,True)
        first,*later = stream.getvalue().splitlines()
        self.assertEqual(len(first),FRAME_MAX)
        self.assertEqual(json.loads(first)['specimen'],'polymer-batch')
        self.assertEqual([json.loads(row)['op'] for row in later], ['anvil','order','preview','seal','receipt','audit_many'])
