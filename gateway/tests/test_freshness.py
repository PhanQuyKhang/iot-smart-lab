import json
import unittest
from gateway.engine import Gateway, RELAY_RESPONSE


class FreshnessTest(unittest.TestCase):
    def setUp(self):
        self.now, self.sent = 0, []
        self.g = Gateway(lambda *a: None, lambda t, d: self.sent.append(d), clock=lambda: self.now)

    def sample(self, seq, temp=31, boot="abcdef01", **kwargs):
        return dict(sample_id=f"{boot}-{seq}", seq=seq, sensor_ok=True, age_ms=0,
                    temperature=temp, humidity=60, **kwargs)

    def ready(self, **kwargs):
        self.g.observe_relay(dict(lease="token", ch1=False, **kwargs))

    def test_sensor_order_age_errors_nan_retained_and_reboot(self):
        self.ready()
        def feed(data, retained=False):
            self.g.on_local("lab/env_sensor/telemetry", json.dumps(data), retained)
        feed(self.sample(1), True)
        self.assertFalse(self.sent)
        feed(self.sample(1))
        self.assertEqual(len(self.sent), 1)
        feed(self.sample(1, temp=20))
        self.assertEqual(self.g.fan.temperature, 31)
        feed(self.sample(0, temp=20))
        self.assertEqual(self.g.fan.temperature, 31)
        feed(self.sample(1, temp=20, boot="abcdef02"))
        self.assertEqual(self.g.fan.temperature, 20)
        feed(self.sample(3, temp=35)) # late packet from previous boot
        self.assertEqual(self.g.fan.temperature, 20)
        data = self.sample(2, boot="abcdef02"); data['sensor_ok'] = False
        feed(data)
        self.assertFalse(self.g.fan.fresh_temperature(self.now))
        data = self.sample(3, boot="abcdef02"); data['age_ms'] = 6001
        feed(data)
        self.assertFalse(self.g.fan.fresh_temperature(self.now))
        feed(self.sample(4, temp=float('nan'), boot="abcdef02"))
        self.assertEqual(self.g.fan.temperature, 20)

    def test_old_frame_cannot_start_intrusion_or_warm_baseline(self):
        self.g.armed = True
        self.now = 10
        self.g.on_vision({"people_count": 3}, captured_at=1)
        self.assertIsNone(self.g.vision_at)
        self.assertFalse(self.g.intrusion)
        self.assertIsNone(self.g.fan.people)

    def test_environment_latch_clear_requires_both_current_low(self):
        self.g.on_reading(self.sample(1, temp=31))
        self.assertIsNone(self.g.environment_alarm)
        self.g.on_reading(self.sample(2, temp=33))
        self.assertTrue(self.g.environment_alarm)
        data=self.sample(3,temp=29); data['humidity']=76
        self.g.on_reading(data)
        self.assertTrue(self.g.environment_alarm)
        self.g.on_reading(self.sample(4,temp=31))
        self.assertTrue(self.g.environment_alarm)
        self.g.on_reading(self.sample(5,temp=29))
        self.assertFalse(self.g.environment_alarm)

    def test_pending_off_survives_safety_and_manual_hold_survives_reconnect(self):
        self.ready(ch1_locked=True)
        f=self.g.fan
        f.temperature_reading(26,0,0)
        for n in range(35):
            f.temperature_reading(26,n,n); f.people_bin(0,n,n)
        self.now=150
        f.temperature_at=f.camera_at=150
        f.on_at=0
        self.g.observe_relay(dict(lease='token',ch1=True,ch1_locked=True))
        f.on_at=0
        self.g.send_wanted()
        self.assertFalse(self.sent)
        self.g.observe_relay(dict(lease='token',ch1=True,ch1_locked=False))
        self.g.send_wanted()
        self.assertFalse(self.sent[-1]['params']['state'])
        f.manual()
        self.g.relay_seen_at=None
        self.g.observe_relay(dict(lease='new-boot',ch1=True,ch1_locked=False))
        self.g.send_wanted()
        self.assertTrue(f.manual_hold)
        self.assertEqual(len(self.sent),1)

    def test_lost_ack_resolves_from_exact_applied_metadata(self):
        self.ready()
        self.g.on_reading(self.sample(1,temp=31))
        command=self.sent[-1]; cid=command['command_id']
        self.now=2
        self.g.observe_relay(dict(lease='token',ch1=True,ch1_command_id=cid,ch1_source='gateway_auto'))
        self.assertEqual(self.g.commands[cid]['status'],'succeeded')
        self.assertEqual(self.g.commands[cid]['result']['confirmed_by'],'relay_telemetry')
        self.assertEqual(self.g.fan.on_at,2)

    def test_relay_manual_metadata_not_undone_by_tick(self):
        self.g.fan.hot = True
        self.g.fan.demand = True
        self.g.fan.target = True
        self.g.fan.temperature_at = 0
        self.ready(ch1_command_id="relay-web-id", ch1_source="relay_web")
        self.g.tick()
        self.assertTrue(self.g.fan.manual_hold)
        self.assertFalse(self.sent)

    def test_manual_ack_then_late_metadata_does_not_reestablish_released_hold(self):
        self.ready()
        result=self.g.submit('setRelay',{'channel':1,'state':False})
        cid=result['command_id']; command=self.sent[-1]
        self.g.on_local(RELAY_RESPONSE,json.dumps(dict(id=command['id'],command_id=cid,success=True,ch1=False)))
        self.assertTrue(self.g.fan.manual_hold)
        self.g.on_reading(self.sample(1,temp=31))
        self.assertFalse(self.g.fan.manual_hold)
        self.ready(ch1_command_id=cid,ch1_source='local_web')
        self.assertFalse(self.g.fan.manual_hold)

    def test_retries_bounded_with_new_ids_and_lock_release(self):
        self.ready()
        self.g.on_reading(self.sample(1))
        ids = set()
        for n in (0, 5, 10):
            if n:
                self.now = n-2; self.ready()
            self.now = n
            self.ready()
            self.g.on_reading(self.sample(n+2))
            self.g.tick()
            command = self.sent[-1]; ids.add(command['command_id'])
            self.g.on_local(RELAY_RESPONSE, json.dumps(dict(id=command['id'],
                command_id=command['command_id'], success=False, reason="test_failure")))
        self.now = 13; self.ready()
        self.now = 15; self.ready(); self.g.on_reading(self.sample(20)); self.g.tick()
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(len(ids), 3)


if __name__ == "__main__":
    unittest.main()
