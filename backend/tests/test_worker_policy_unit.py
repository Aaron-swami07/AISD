"""Database-free tests; runnable with unittest without pytest DB fixtures."""
import unittest
from datetime import datetime, timedelta, timezone

from app.services.lifecycle_policy import ParticipationFact as Fact, readiness_count, plan_lifecycle
from app.services.delivery_policy import retry_at, email_message_id

NOW = datetime(2026, 12, 14, 8, tzinfo=timezone.utc)
START = NOW + timedelta(hours=4)
END = START + timedelta(hours=1, minutes=30)


class WorkerPolicyTests(unittest.TestCase):
    def plan(self, **kwargs):
        return plan_lifecycle(**dict(dict(status="CONFIRMED", start=START, end=END,
            minimum=2, now=NOW, players_at_deadline=2), **kwargs))

    def test_nothing_before_checkpoint(self):
        self.assertFalse(self.plan(now=NOW-timedelta(microseconds=1)).record_readiness)

    def test_exact_checkpoint_records_minimum(self):
        self.assertTrue(self.plan().record_readiness)
        self.assertEqual(self.plan().transitions, ())

    def test_under_minimum_cancels_at_checkpoint(self):
        result = self.plan(players_at_deadline=1)
        self.assertEqual(result.transitions[0].status, "CANCELLED")
        self.assertEqual(result.transitions[0].effective_at, NOW)

    def test_unknown_history_requires_review(self):
        self.assertIsNotNone(self.plan(players_at_deadline=None).review_reason)

    def test_target_is_not_a_start_requirement(self):
        self.assertEqual([t.status for t in self.plan(now=START).transitions], ["IN_PROGRESS"])

    def test_catch_up_after_downtime_records_both_transitions(self):
        result = self.plan(now=END+timedelta(days=1))
        self.assertEqual([t.status for t in result.transitions], ["IN_PROGRESS", "COMPLETED"])
        self.assertEqual([t.effective_at for t in result.transitions], [START, END])

    def test_completed_never_reopens(self):
        for status in ("COMPLETED", "CANCELLED", "CLOSED", "ENDED_EARLY"):
            self.assertEqual(self.plan(status=status).transitions, ())

    def test_extension_uses_actual_end(self):
        self.assertEqual(self.plan(status="IN_PROGRESS", now=END-timedelta(microseconds=1)).transitions, ())
        self.assertEqual(self.plan(status="IN_PROGRESS", now=END).transitions[0].status, "COMPLETED")

    def test_legacy_end_not_invented(self):
        self.assertIsNotNone(self.plan(end=None).review_reason)

    def test_readiness_record_is_not_recomputed_from_later_departures(self):
        self.assertFalse(self.plan(readiness_recorded=True, players_at_deadline=0).record_readiness)
        self.assertEqual(self.plan(readiness_recorded=True, players_at_deadline=0).transitions, ())

    def test_late_joins_cannot_repair_missed_checkpoint(self):
        histories={"owner":(Fact(1,"JOINED",NOW-timedelta(hours=1)),),
            "late":(Fact(1,"JOINED",NOW+timedelta(seconds=1)),)}
        self.assertEqual(readiness_count(histories,NOW),1)

    def test_undo_after_checkpoint_cannot_invent_earlier_readiness(self):
        facts=(Fact(1,"JOINED",NOW-timedelta(hours=1)),Fact(2,"LEFT",NOW-timedelta(seconds=1)),Fact(3,"UNDO_LEFT",NOW+timedelta(seconds=1)))
        self.assertEqual(readiness_count({"player":facts},NOW),0)

    def test_incomplete_history_requires_review(self):
        self.assertIsNone(readiness_count({"player":(Fact(2,"LEFT",NOW),)},NOW))
        self.assertIsNone(readiness_count({"player":()},NOW))

    def test_exact_checkpoint_join_counts(self):
        self.assertEqual(readiness_count({"player":(Fact(1,"JOINED",NOW),)},NOW),1)

    def test_invalid_clock_is_rejected(self):
        with self.assertRaises(ValueError): self.plan(now=NOW.replace(tzinfo=None))

    def test_invalid_end_is_rejected(self):
        with self.assertRaises(ValueError): self.plan(end=START)

    def test_retry_backoff_is_bounded(self):
        delays=[(retry_at(attempt=i,now=NOW,transient=True)-NOW).total_seconds() for i in range(1,8)]
        self.assertEqual(delays,[30,60,120,240,480,960,1920])
        self.assertIsNone(retry_at(attempt=8,now=NOW,transient=True))

    def test_permanent_failure_is_not_retried(self):
        self.assertIsNone(retry_at(attempt=1,now=NOW,transient=False))

    def test_message_identity_stable_and_contains_no_recipient(self):
        self.assertEqual(email_message_id("notice-1"),email_message_id("notice-1"))
        self.assertNotEqual(email_message_id("notice-1"),email_message_id("notice-2"))


if __name__ == "__main__":
    unittest.main()
