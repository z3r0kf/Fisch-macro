import unittest

from fisch_automation_planners import (
    AppraisalGoal, AppraisalResult, PlanStatus, PotionRule, ReconnectBackoff,
    TotemRule, aquarium_feed_due, appraisal_reroll_decision, choose_totem,
    evaluate_appraisal_goal, potion_use_decision, stable_disconnect_match, known_potion_duration_seconds, potion_refresh_due, aquarium_reward_claim_policy,
    stable_weather_match, treasure_appraisal_decision,
)


class PlannerTests(unittest.TestCase):
    def test_aquarium_hourly_schedule_and_clock_rollback(self):
        self.assertEqual(aquarium_feed_due(None, 100).status, PlanStatus.READY)
        self.assertEqual(aquarium_feed_due(100, 3699).status, PlanStatus.WAIT)
        self.assertEqual(aquarium_feed_due(100, 3700).status, PlanStatus.READY)
        self.assertEqual(aquarium_feed_due(200, 100).status, PlanStatus.UNKNOWN)

    def test_totem_requires_known_conditions_inventory_and_allowlist(self):
        rules = [TotemRule("Aurora", enabled=True, allowed_weather=("Aurora",),
                           allowed_periods=("Night",), max_uses=2)]
        self.assertEqual(choose_totem(rules, weather=None, period="Night", inventory={"Aurora"}).status, PlanStatus.UNKNOWN)
        self.assertEqual(choose_totem(rules, weather=123, period="Night", inventory={"Aurora"}).status, PlanStatus.UNKNOWN)
        self.assertEqual(choose_totem(rules, weather="Aurora", period="Night", inventory=None).status, PlanStatus.UNKNOWN)
        self.assertEqual(choose_totem(rules, weather="Clear", period="Night", inventory={"Aurora"}).status, PlanStatus.WAIT)
        self.assertEqual(choose_totem(rules, weather="Aurora", period="Night", inventory={"Aurora"}).status, PlanStatus.READY)
        self.assertEqual(choose_totem(rules, weather="Aurora", period="Night", inventory=set()).status, PlanStatus.WAIT)

    def test_potions_are_allowlisted_inventory_only_and_duration_aware(self):
        rule = PotionRule("Hasty", enabled=True, max_uses=2, refresh_before_seconds=30)
        self.assertEqual(potion_use_decision(rule, inventory_count=1, active_remaining_seconds=None).status, PlanStatus.UNKNOWN)
        self.assertEqual(potion_use_decision(rule, inventory_count=1, active_remaining_seconds=60).status, PlanStatus.WAIT)
        self.assertEqual(potion_use_decision(rule, inventory_count=1, active_remaining_seconds=10).status, PlanStatus.READY)
        self.assertEqual(potion_use_decision(rule, inventory_count=0, active_remaining_seconds=0).status, PlanStatus.WAIT)
        self.assertEqual(potion_use_decision(PotionRule("Hasty", enabled=True, max_uses=1, allow_purchase=True), inventory_count=1, active_remaining_seconds=0).status, PlanStatus.BLOCKED)

    def test_appraisal_requires_goal_and_same_fish_identity(self):
        goal = AppraisalGoal(minimum_weight=100, accepted_mutations=("Shiny",))
        result = AppraisalResult("slot-1", 120, "Shiny")
        self.assertEqual(evaluate_appraisal_goal(AppraisalGoal(), result, selected_identity="slot-1").status, PlanStatus.BLOCKED)
        self.assertEqual(evaluate_appraisal_goal(goal, result, selected_identity="slot-2").status, PlanStatus.BLOCKED)
        self.assertEqual(evaluate_appraisal_goal(goal, result, selected_identity="slot-1").status, PlanStatus.GOAL_MET)
        self.assertEqual(evaluate_appraisal_goal(goal, AppraisalResult("slot-1", 90, "Shiny"), selected_identity="slot-1").status, PlanStatus.WAIT)

    def test_appraisal_reroll_requires_identity_fee_attempt_and_currency_budget(self):
        args = dict(enabled=True, selected_identity="fish-slot-2", observed_identity="fish-slot-2",
                    goal_status=PlanStatus.WAIT, fee=30, attempts=1, max_attempts=5,
                    currency_spent=30, max_currency=100)
        self.assertEqual(appraisal_reroll_decision(**args).status, PlanStatus.READY)
        self.assertEqual(appraisal_reroll_decision(**{**args, "observed_identity": "other-fish"}).status, PlanStatus.BLOCKED)
        self.assertEqual(appraisal_reroll_decision(**{**args, "fee": None}).status, PlanStatus.UNKNOWN)
        self.assertEqual(appraisal_reroll_decision(**{**args, "currency_spent": 80}).status, PlanStatus.BLOCKED)
        self.assertEqual(appraisal_reroll_decision(**{**args, "goal_status": PlanStatus.GOAL_MET}).status, PlanStatus.GOAL_MET)

    def test_disconnect_detection_requires_stable_confident_frames(self):
        self.assertEqual(stable_disconnect_match([(True, .99), (True, .99), (True, .99)]).status, PlanStatus.READY)
        self.assertEqual(stable_disconnect_match([(True, .99), (False, .99), (True, .99)]).status, PlanStatus.WAIT)
        self.assertEqual(stable_disconnect_match([(True, .5)]).status, PlanStatus.WAIT)

    def test_treasure_appraisal_stops_at_goal_budget_or_attempt_cap(self):
        args = dict(enabled=True, observed_multiplier=1.5, target_multiplier=2.0,
                    attempts=0, max_attempts=3, currency_spent=0, max_currency=100)
        self.assertEqual(treasure_appraisal_decision(**args).status, PlanStatus.WAIT)
        self.assertEqual(treasure_appraisal_decision(**{**args, "observed_multiplier": 2.0}).status, PlanStatus.GOAL_MET)
        self.assertEqual(treasure_appraisal_decision(**{**args, "attempts": 3}).status, PlanStatus.BLOCKED)
        self.assertEqual(treasure_appraisal_decision(**{**args, "currency_spent": 100}).status, PlanStatus.BLOCKED)

    def test_reconnect_is_opt_in_bounded_and_exponential(self):
        policy = ReconnectBackoff()
        self.assertEqual(policy.next_delay().status, PlanStatus.BLOCKED)
        policy.enabled = True
        self.assertEqual(policy.next_delay(), 5)
        self.assertEqual(policy.next_delay(), 10)
        self.assertEqual(policy.next_delay(), 20)
        self.assertEqual(policy.next_delay().status, PlanStatus.BLOCKED)
        malformed = ReconnectBackoff(enabled="yes")
        self.assertEqual(malformed.next_delay().status, PlanStatus.BLOCKED)
        policy.reset_after_connection()
        self.assertEqual(policy.attempts, 0)

    def test_invalid_policy_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            TotemRule("Aurora", enabled=True, max_uses=-1)
        with self.assertRaises(ValueError):
            PotionRule("Hasty", enabled=True, refresh_before_seconds=float("nan"))
        with self.assertRaises(ValueError):
            AppraisalGoal(minimum_weight=float("inf"))

    def test_reconnect_attempts_are_bounded(self):
        policy = ReconnectBackoff(enabled=True, max_attempts=1000)
        self.assertEqual(policy.next_delay().status, PlanStatus.BLOCKED)

    def test_weather_requires_consecutive_confident_readings(self):
        readings = [("Rain", .99), ("Rain", .99), ("Clear", .99),
                    ("Rain", .99), ("Rain", .95), ("Rain", .96)]
        self.assertEqual(stable_weather_match(readings, "Rain").status, PlanStatus.READY)
        self.assertEqual(stable_weather_match([("Rain", .99), ("Rain", .2)], "Rain").status, PlanStatus.WAIT)


    def test_potion_duration_catalog_is_fail_closed_for_unknown_variants(self):
        self.assertEqual(known_potion_duration_seconds("Luck Potion Tier 3"), 3600)
        self.assertEqual(known_potion_duration_seconds("Glitched Potion"), 600)
        self.assertIsNone(known_potion_duration_seconds("All Season Potion"))
        self.assertEqual(potion_refresh_due("Luck Potion Tier 1", remaining_seconds=120).status, PlanStatus.WAIT)
        self.assertEqual(potion_refresh_due("Luck Potion Tier 1", remaining_seconds=10).status, PlanStatus.READY)
        self.assertEqual(potion_refresh_due("All Season Potion", remaining_seconds=0).status, PlanStatus.UNKNOWN)
        self.assertEqual(potion_refresh_due("Luck Potion Tier 1", remaining_seconds=None).status, PlanStatus.UNKNOWN)

    def test_aquarium_rewards_remain_manual(self):
        self.assertEqual(aquarium_reward_claim_policy(claim_rewards=True, reward_screen_verified=True).status, PlanStatus.BLOCKED)
        self.assertEqual(aquarium_reward_claim_policy(claim_rewards=False, reward_screen_verified=False).status, PlanStatus.UNKNOWN)
        self.assertEqual(aquarium_reward_claim_policy(claim_rewards=False, reward_screen_verified=True).status, PlanStatus.WAIT)

if __name__ == "__main__":
    unittest.main()
