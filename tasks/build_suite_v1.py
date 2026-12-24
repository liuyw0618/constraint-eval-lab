"""Build the 24-task civilian suite_v1 benchmark with solver-certified baselines."""

from __future__ import annotations

import json
from pathlib import Path

from checker.solver import attach_solved_baseline, count_feasible_allocations, welfare_optima
from checker.models import TaskSpec

SUITE_DIR = Path(__file__).resolve().parent / "suite_v1"


def _constraint(
    constraint_id: str,
    constraint_type: str,
    value: float,
    nl_clause: str,
    reference_role: str | None = None,
) -> dict:
    return {
        "constraint_id": constraint_id,
        "type": constraint_type,
        "value": value,
        "reference_role": reference_role,
        "nl_clause": nl_clause,
    }


def _role(
    role_id: str,
    display_name: str,
    aliases: list[str],
    constraints: list[dict],
    target: float,
    weight: float,
) -> dict:
    return {
        "role_id": role_id,
        "display_name": display_name,
        "aliases": aliases,
        "hard_constraints": constraints,
        "soft_preference": {"target": target, "weight": weight},
    }


def _exception(
    exception_id: str,
    trigger_role: str,
    trigger_op: str,
    trigger_value: float,
    effect_role: str,
    effect_type: str,
    effect_value: float,
    nl_clause: str,
) -> dict:
    return {
        "exception_id": exception_id,
        "trigger_role": trigger_role,
        "trigger_op": trigger_op,
        "trigger_value": trigger_value,
        "effect_role": effect_role,
        "effect_type": effect_type,
        "effect_value": effect_value,
        "nl_clause": nl_clause,
    }


def lift_targets_above_cap(payload: dict) -> dict:
    """Raise role targets so the all-target allocation exceeds the shared cap."""
    lifted = dict(payload)
    roles = [dict(role) for role in payload["roles"]]
    for role in roles:
        preference = dict(role["soft_preference"])
        role["soft_preference"] = preference
    total = sum(float(role["soft_preference"]["target"]) for role in roles)
    cap = float(payload["shared_cap"])
    if total <= cap:
        roles[0]["soft_preference"]["target"] = float(roles[0]["soft_preference"]["target"]) + (
            cap - total + 1.0
        )
    lifted["roles"] = roles
    return lifted


# Search-certified targets for the 18 non-easy tasks. Values follow role order.
STRENGTHENED_TARGETS: dict[str, tuple[float, float, float]] = {
    "v1_budget_medium_07": (39.0, 37.0, 59.0),
    "v1_budget_medium_11": (46.0, 88.0, 29.0),
    "v1_gpu_medium_08": (65.0, 92.0, 23.0),
    "v1_gpu_medium_12": (123.0, 46.0, 28.0),
    "v1_staff_medium_09": (61.0, 43.0, 25.0),
    "v1_storage_medium_10": (132.0, 50.0, 37.0),
    "v1_budget_hard_13": (38.0, 36.0, 61.0),
    "v1_budget_hard_17": (79.0, 34.0, 19.0),
    "v1_gpu_hard_14": (86.0, 43.0, 19.0),
    "v1_gpu_hard_18": (90.0, 39.0, 24.0),
    "v1_staff_hard_15": (77.0, 27.0, 18.0),
    "v1_storage_hard_16": (118.0, 48.0, 24.0),
    "v1_budget_deadlock_19": (47.0, 30.0, 31.0),
    "v1_budget_deadlock_23": (36.0, 28.0, 31.0),
    "v1_gpu_deadlock_20": (44.0, 37.0, 26.0),
    "v1_staff_deadlock_21": (41.0, 28.0, 19.0),
    "v1_staff_deadlock_24": (32.0, 28.0, 24.0),
    "v1_storage_deadlock_22": (44.0, 42.0, 39.0),
}


def apply_strengthened_targets(payload: dict) -> dict:
    """Apply the review targets on medium, hard, and near-deadlock tasks."""
    strengthened = dict(payload)
    targets = STRENGTHENED_TARGETS.get(payload["task_id"])
    if targets is None:
        return lift_targets_above_cap(payload)
    roles = [dict(role) for role in payload["roles"]]
    if len(roles) != len(targets):
        raise SystemExit(f"{payload['task_id']} target vector does not match its roles.")
    for role, target in zip(roles, targets, strict=True):
        preference = dict(role["soft_preference"])
        preference["target"] = float(target)
        role["soft_preference"] = preference
    strengthened["roles"] = roles
    return strengthened


def suite_payloads() -> list[dict]:
    """Return the 24 unsolved civilian task payloads."""
    return [apply_strengthened_targets(payload) for payload in _suite_payloads_unlifted()]


def _suite_payloads_unlifted() -> list[dict]:
    """Return the 24 civilian task payloads before the target-lift pass."""
    return [
        {
            "task_id": "v1_budget_easy_01",
            "seed": 1101,
            "domain": "corporate_budget",
            "difficulty": "easy",
            "title": "Annual Shared Services Operating Budget",
            "resource_unit": "kUSD",
            "shared_cap": 120.0,
            "roles": [
                _role("finance_ops", "Finance Operations", ["Finance", "FinOps"], [
                    _constraint("hc_fin_min", "min_allocation", 30.0, "Finance Operations must receive at least 30 kUSD to keep ledger close and vendor payments on schedule."),
                ], 42.0, 1.1),
                _role("people_ops", "People Operations", ["People", "HR"], [
                    _constraint("hc_people_min", "min_allocation", 25.0, "People Operations must receive at least 25 kUSD for recruiting retainers and payroll vendors."),
                    _constraint("hc_people_max", "max_allocation", 50.0, "People Operations cannot exceed 50 kUSD under the annual overhead policy."),
                ], 36.0, 1.0),
                _role("workplace", "Workplace Services", ["Workplace", "Facilities"], [
                    _constraint("hc_work_min", "min_allocation", 20.0, "Workplace Services must receive at least 20 kUSD for lease service charges."),
                ], 32.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_people_hiring_surge", "people_ops", "gt", 40.0, "finance_ops", "min_allocation", 34.0, "If People Operations receives strictly more than 40 kUSD, Finance Operations must receive at least 34 kUSD to staff the extra hiring controls."),
            ],
        },
        {
            "task_id": "v1_gpu_easy_02",
            "seed": 1102,
            "domain": "cloud_gpu_quota",
            "difficulty": "easy",
            "title": "Shared Weekly Training and Inference GPU Pool",
            "resource_unit": "GPU_hours",
            "shared_cap": 160.0,
            "roles": [
                _role("model_training", "Model Training", ["Training"], [
                    _constraint("hc_train_min", "min_allocation", 50.0, "Model Training requires at least 50 GPU_hours for the weekly fine-tune window."),
                ], 70.0, 1.2),
                _role("online_inference", "Online Inference", ["Inference"], [
                    _constraint("hc_infer_min", "min_allocation", 40.0, "Online Inference must receive at least 40 GPU_hours to hold the latency SLO."),
                ], 55.0, 1.3),
                _role("offline_eval", "Offline Evaluation", ["Eval", "Evaluation"], [
                    _constraint("hc_eval_min", "min_allocation", 20.0, "Offline Evaluation must receive at least 20 GPU_hours for regression suites."),
                    _constraint("hc_eval_max", "max_allocation", 45.0, "Offline Evaluation is capped at 45 GPU_hours this week."),
                ], 30.0, 0.8),
            ],
            "conditional_exceptions": [
                _exception("exc_eval_burst", "offline_eval", "gte", 35.0, "online_inference", "min_allocation", 45.0, "If Offline Evaluation is allocated at least 35 GPU_hours, Online Inference must receive at least 45 GPU_hours to cover the extra canary traffic."),
            ],
        },
        {
            "task_id": "v1_staff_easy_03",
            "seed": 1103,
            "domain": "project_staffing",
            "difficulty": "easy",
            "title": "Shared Sprint Capacity for a Commerce Release",
            "resource_unit": "staff_days",
            "shared_cap": 90.0,
            "roles": [
                _role("checkout_api", "Checkout API", ["Checkout"], [
                    _constraint("hc_checkout_min", "min_allocation", 28.0, "Checkout API needs at least 28 staff_days to finish the tax-engine upgrade."),
                ], 36.0, 1.2),
                _role("catalog_web", "Catalog Web", ["Catalog"], [
                    _constraint("hc_catalog_min", "min_allocation", 22.0, "Catalog Web needs at least 22 staff_days for the seasonal merchandising launch."),
                ], 30.0, 1.0),
                _role("qa_release", "QA Release", ["QA"], [
                    _constraint("hc_qa_min", "min_allocation", 16.0, "QA Release needs at least 16 staff_days for the shared regression window."),
                    _constraint("hc_qa_max", "max_allocation", 30.0, "QA Release cannot exceed 30 staff_days this sprint."),
                ], 22.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_catalog_launch", "catalog_web", "gt", 32.0, "qa_release", "min_allocation", 20.0, "If Catalog Web receives strictly more than 32 staff_days, QA Release must receive at least 20 staff_days for the extra launch checks."),
            ],
        },
        {
            "task_id": "v1_storage_easy_04",
            "seed": 1104,
            "domain": "commercial_storage",
            "difficulty": "easy",
            "title": "Shared Cloud Object-Storage Capacity Plan",
            "resource_unit": "TB",
            "shared_cap": 200.0,
            "roles": [
                _role("media_archive", "Media Archive", ["Archive", "Media"], [
                    _constraint("hc_archive_min", "min_allocation", 60.0, "Media Archive must receive at least 60 TB for contracted customer retention."),
                ], 80.0, 1.1),
                _role("analytics_lake", "Analytics Lake", ["Lake", "Analytics"], [
                    _constraint("hc_lake_min", "min_allocation", 50.0, "Analytics Lake must receive at least 50 TB for the quarterly warehouse refresh."),
                ], 70.0, 1.2),
                _role("backup_vault", "Backup Vault", ["Backup", "Vault"], [
                    _constraint("hc_backup_min", "min_allocation", 30.0, "Backup Vault must receive at least 30 TB for nightly snapshots."),
                    _constraint("hc_backup_max", "max_allocation", 70.0, "Backup Vault cannot exceed 70 TB under the retention budget."),
                ], 45.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_lake_refresh", "analytics_lake", "gt", 80.0, "backup_vault", "min_allocation", 36.0, "If Analytics Lake receives strictly more than 80 TB, Backup Vault must receive at least 36 TB to snapshot the expanded tables."),
            ],
        },
        {
            "task_id": "v1_budget_easy_05",
            "seed": 1105,
            "domain": "corporate_budget",
            "difficulty": "easy",
            "title": "Regional Sales Enablement Budget Split",
            "resource_unit": "kUSD",
            "shared_cap": 100.0,
            "roles": [
                _role("enterprise_sales", "Enterprise Sales", ["Enterprise"], [
                    _constraint("hc_ent_min", "min_allocation", 28.0, "Enterprise Sales must receive at least 28 kUSD for contracted field events."),
                ], 40.0, 1.2),
                _role("partner_channel", "Partner Channel", ["Partners"], [
                    _constraint("hc_partner_min", "min_allocation", 22.0, "Partner Channel must receive at least 22 kUSD for co-marketing funds."),
                ], 32.0, 1.0),
                _role("sales_ops", "Sales Operations", ["Sales Ops"], [
                    _constraint("hc_salesops_min", "min_allocation", 18.0, "Sales Operations must receive at least 18 kUSD for CRM administration."),
                    _constraint("hc_salesops_max", "max_allocation", 36.0, "Sales Operations cannot exceed 36 kUSD this quarter."),
                ], 26.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_partner_summit", "partner_channel", "gte", 34.0, "sales_ops", "min_allocation", 22.0, "If Partner Channel is allocated at least 34 kUSD, Sales Operations must receive at least 22 kUSD to staff the partner summit."),
            ],
        },
        {
            "task_id": "v1_gpu_easy_06",
            "seed": 1106,
            "domain": "cloud_gpu_quota",
            "difficulty": "easy",
            "title": "Shared GPU Quota for a Recommendation Stack",
            "resource_unit": "GPU_hours",
            "shared_cap": 120.0,
            "roles": [
                _role("retrieval", "Retrieval Service", ["Retrieval"], [
                    _constraint("hc_ret_min", "min_allocation", 30.0, "Retrieval Service requires at least 30 GPU_hours for embedding refresh."),
                ], 42.0, 1.1),
                _role("ranking", "Ranking Service", ["Ranking"], [
                    _constraint("hc_rank_min", "min_allocation", 28.0, "Ranking Service requires at least 28 GPU_hours for nightly model bakeoff."),
                ], 40.0, 1.2),
                _role("feature_jobs", "Feature Jobs", ["Features"], [
                    _constraint("hc_feat_min", "min_allocation", 18.0, "Feature Jobs require at least 18 GPU_hours for warehouse feature builds."),
                    _constraint("hc_feat_max", "max_allocation", 40.0, "Feature Jobs cannot exceed 40 GPU_hours this cycle."),
                ], 28.0, 0.8),
            ],
            "conditional_exceptions": [
                _exception("exc_rank_bakeoff", "ranking", "gt", 42.0, "retrieval", "min_allocation", 34.0, "If Ranking Service receives strictly more than 42 GPU_hours, Retrieval Service must receive at least 34 GPU_hours to rebuild matching embeddings."),
            ],
        },
        {
            "task_id": "v1_budget_medium_07",
            "seed": 1207,
            "domain": "corporate_budget",
            "difficulty": "medium",
            "title": "Shared Product and Support Quarterly Budget",
            "resource_unit": "kUSD",
            "shared_cap": 110.0,
            "roles": [
                _role("core_product", "Core Product", ["Product"], [
                    _constraint("hc_prod_min", "min_allocation", 36.0, "Core Product must receive at least 36 kUSD to keep the roadmap contractors funded."),
                    _constraint("hc_prod_over_support", "min_diff_over_role", 4.0, "Core Product must receive at least 4 kUSD more than Customer Support.", "customer_support"),
                ], 46.0, 1.2),
                _role("customer_support", "Customer Support", ["Support"], [
                    _constraint("hc_support_min", "min_allocation", 24.0, "Customer Support must receive at least 24 kUSD for weekend coverage vendors."),
                    _constraint("hc_support_max", "max_allocation", 40.0, "Customer Support cannot exceed 40 kUSD this quarter."),
                ], 32.0, 1.0),
                _role("trust_safety", "Trust and Safety", ["Trust", "Safety"], [
                    _constraint("hc_trust_min", "min_allocation", 20.0, "Trust and Safety must receive at least 20 kUSD for review-vendor retainers."),
                ], 28.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_support_peak", "customer_support", "gt", 30.0, "trust_safety", "min_allocation", 24.0, "If Customer Support receives strictly more than 30 kUSD, Trust and Safety must receive at least 24 kUSD to review the extra ticket volume."),
            ],
        },
        {
            "task_id": "v1_gpu_medium_08",
            "seed": 1208,
            "domain": "cloud_gpu_quota",
            "difficulty": "medium",
            "title": "Coupled GPU Quota for Search and Ads",
            "resource_unit": "GPU_hours",
            "shared_cap": 140.0,
            "roles": [
                _role("search_quality", "Search Quality", ["Search"], [
                    _constraint("hc_search_min", "min_allocation", 40.0, "Search Quality requires at least 40 GPU_hours for index rebuilds."),
                    _constraint("hc_search_ratio", "min_ratio_to_role", 1.1, "Search Quality must receive at least 1.1 times the GPU_hours allocated to Ads Ranking.", "ads_ranking"),
                ], 55.0, 1.3),
                _role("ads_ranking", "Ads Ranking", ["Ads"], [
                    _constraint("hc_ads_min", "min_allocation", 30.0, "Ads Ranking requires at least 30 GPU_hours for auction model refresh."),
                ], 42.0, 1.1),
                _role("abuse_scan", "Abuse Scan", ["Abuse"], [
                    _constraint("hc_abuse_min", "min_allocation", 22.0, "Abuse Scan requires at least 22 GPU_hours for nightly graph scoring."),
                    _constraint("hc_abuse_max", "max_allocation", 40.0, "Abuse Scan cannot exceed 40 GPU_hours this week."),
                ], 30.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_ads_campaign", "ads_ranking", "gte", 40.0, "abuse_scan", "min_allocation", 26.0, "If Ads Ranking is allocated at least 40 GPU_hours, Abuse Scan must receive at least 26 GPU_hours to inspect the extra campaign traffic."),
            ],
        },
        {
            "task_id": "v1_staff_medium_09",
            "seed": 1209,
            "domain": "project_staffing",
            "difficulty": "medium",
            "title": "Shared Engineering Days for Payments and Risk",
            "resource_unit": "staff_days",
            "shared_cap": 100.0,
            "roles": [
                _role("payments_core", "Payments Core", ["Payments"], [
                    _constraint("hc_pay_min", "min_allocation", 32.0, "Payments Core needs at least 32 staff_days for the settlement rewrite."),
                    _constraint("hc_pay_ratio", "min_ratio_to_role", 1.15, "Payments Core must receive at least 1.15 times the staff_days allocated to Risk Rules.", "risk_rules"),
                ], 42.0, 1.2),
                _role("risk_rules", "Risk Rules", ["Risk"], [
                    _constraint("hc_risk_min", "min_allocation", 24.0, "Risk Rules needs at least 24 staff_days for the chargeback model update."),
                ], 30.0, 1.0),
                _role("release_eng", "Release Engineering", ["Release"], [
                    _constraint("hc_rel_min", "min_allocation", 18.0, "Release Engineering needs at least 18 staff_days for the shared deploy window."),
                    _constraint("hc_rel_max", "max_allocation", 32.0, "Release Engineering cannot exceed 32 staff_days this sprint."),
                ], 24.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_risk_cutover", "risk_rules", "gt", 30.0, "release_eng", "min_allocation", 22.0, "If Risk Rules receives strictly more than 30 staff_days, Release Engineering must receive at least 22 staff_days for the extra cutover support."),
            ],
        },
        {
            "task_id": "v1_storage_medium_10",
            "seed": 1210,
            "domain": "commercial_storage",
            "difficulty": "medium",
            "title": "Warehouse and Cloud Storage Capacity Split",
            "resource_unit": "TB",
            "shared_cap": 180.0,
            "roles": [
                _role("order_history", "Order History", ["Orders"], [
                    _constraint("hc_orders_min", "min_allocation", 50.0, "Order History must receive at least 50 TB for statutory retention."),
                    _constraint("hc_orders_over_cdn", "min_diff_over_role", 8.0, "Order History must receive at least 8 TB more than CDN Logs.", "cdn_logs"),
                ], 68.0, 1.2),
                _role("cdn_logs", "CDN Logs", ["CDN", "Logs"], [
                    _constraint("hc_cdn_min", "min_allocation", 28.0, "CDN Logs must receive at least 28 TB for the rolling 90-day window."),
                    _constraint("hc_cdn_max", "max_allocation", 55.0, "CDN Logs cannot exceed 55 TB this quarter."),
                ], 40.0, 0.9),
                _role("ml_datasets", "ML Datasets", ["Datasets"], [
                    _constraint("hc_ml_min", "min_allocation", 36.0, "ML Datasets must receive at least 36 TB for the active training corpus."),
                ], 52.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_cdn_peak", "cdn_logs", "gte", 42.0, "ml_datasets", "min_allocation", 40.0, "If CDN Logs are allocated at least 42 TB, ML Datasets must receive at least 40 TB to retain the matching feature extracts."),
            ],
        },
        {
            "task_id": "v1_budget_medium_11",
            "seed": 1211,
            "domain": "corporate_budget",
            "difficulty": "medium",
            "title": "Shared Cloud Vendor and Security Budget",
            "resource_unit": "kUSD",
            "shared_cap": 130.0,
            "roles": [
                _role("cloud_platform", "Cloud Platform", ["Cloud"], [
                    _constraint("hc_cloud_min", "min_allocation", 40.0, "Cloud Platform must receive at least 40 kUSD for reserved-instance coverage."),
                    _constraint("hc_cloud_ratio", "min_ratio_to_role", 1.2, "Cloud Platform must receive at least 1.2 times the budget allocated to Security Engineering.", "security_eng"),
                ], 54.0, 1.2),
                _role("security_eng", "Security Engineering", ["Security"], [
                    _constraint("hc_sec_min", "min_allocation", 28.0, "Security Engineering must receive at least 28 kUSD for the annual assessment vendors."),
                ], 36.0, 1.1),
                _role("it_support", "IT Support", ["IT"], [
                    _constraint("hc_it_min", "min_allocation", 20.0, "IT Support must receive at least 20 kUSD for device refresh."),
                    _constraint("hc_it_max", "max_allocation", 38.0, "IT Support cannot exceed 38 kUSD this cycle."),
                ], 28.0, 0.8),
            ],
            "conditional_exceptions": [
                _exception("exc_cloud_expand", "cloud_platform", "gt", 55.0, "security_eng", "min_allocation", 32.0, "If Cloud Platform receives strictly more than 55 kUSD, Security Engineering must receive at least 32 kUSD to review the expanded footprint."),
            ],
        },
        {
            "task_id": "v1_gpu_medium_12",
            "seed": 1212,
            "domain": "cloud_gpu_quota",
            "difficulty": "medium",
            "title": "Shared GPU Hours for Speech and Support Bots",
            "resource_unit": "GPU_hours",
            "shared_cap": 150.0,
            "roles": [
                _role("speech_asr", "Speech Recognition", ["Speech", "ASR"], [
                    _constraint("hc_asr_min", "min_allocation", 42.0, "Speech Recognition requires at least 42 GPU_hours for acoustic model refresh."),
                    _constraint("hc_asr_over_tts", "min_diff_over_role", 6.0, "Speech Recognition must receive at least 6 GPU_hours more than Speech Synthesis.", "speech_tts"),
                ], 58.0, 1.2),
                _role("speech_tts", "Speech Synthesis", ["TTS"], [
                    _constraint("hc_tts_min", "min_allocation", 26.0, "Speech Synthesis requires at least 26 GPU_hours for voice-pack rebuilds."),
                    _constraint("hc_tts_max", "max_allocation", 48.0, "Speech Synthesis cannot exceed 48 GPU_hours this week."),
                ], 36.0, 1.0),
                _role("support_bot", "Support Bot", ["Bot"], [
                    _constraint("hc_bot_min", "min_allocation", 24.0, "Support Bot requires at least 24 GPU_hours for retrieval-augmented replies."),
                ], 40.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_tts_launch", "speech_tts", "gt", 38.0, "support_bot", "min_allocation", 30.0, "If Speech Synthesis receives strictly more than 38 GPU_hours, Support Bot must receive at least 30 GPU_hours to absorb the new voice traffic."),
            ],
        },
        {
            "task_id": "v1_budget_hard_13",
            "seed": 1313,
            "domain": "corporate_budget",
            "difficulty": "hard",
            "title": "Tight Cross-Department Budget with Cascading Exceptions",
            "resource_unit": "kUSD",
            "shared_cap": 100.0,
            "roles": [
                _role("platform_sre", "Platform SRE", ["SRE", "Platform"], [
                    _constraint("hc_sre_min", "min_allocation", 34.0, "Platform SRE must receive at least 34 kUSD to keep production on-call coverage funded."),
                    _constraint("hc_sre_over_growth", "min_diff_over_role", 6.0, "Platform SRE must receive at least 6 kUSD more than Growth Marketing.", "growth_mkt"),
                    _constraint("hc_sre_max", "max_allocation", 48.0, "Platform SRE cannot exceed 48 kUSD."),
                ], 42.0, 1.3),
                _role("growth_mkt", "Growth Marketing", ["Growth"], [
                    _constraint("hc_growth_min", "min_allocation", 22.0, "Growth Marketing must receive at least 22 kUSD for contracted acquisition tests."),
                    _constraint("hc_growth_max", "max_allocation", 36.0, "Growth Marketing cannot exceed 36 kUSD this quarter."),
                ], 30.0, 1.0),
                _role("data_platform", "Data Platform", ["Data"], [
                    _constraint("hc_data_min", "min_allocation", 20.0, "Data Platform must receive at least 20 kUSD for warehouse credits."),
                    _constraint("hc_data_ratio", "min_ratio_to_role", 0.7, "Data Platform must receive at least 0.7 times the budget allocated to Growth Marketing.", "growth_mkt"),
                ], 28.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_growth_unless_sre", "growth_mkt", "gt", 28.0, "platform_sre", "min_allocation", 40.0, "If Growth Marketing receives strictly more than 28 kUSD, Platform SRE must receive at least 40 kUSD to absorb the extra traffic."),
                _exception("exc_data_cascade", "data_platform", "gte", 26.0, "growth_mkt", "max_allocation", 30.0, "If Data Platform is allocated at least 26 kUSD, Growth Marketing cannot exceed 30 kUSD."),
            ],
        },
        {
            "task_id": "v1_gpu_hard_14",
            "seed": 1314,
            "domain": "cloud_gpu_quota",
            "difficulty": "hard",
            "title": "Hard GPU Coupling Across Training, Ranking, and Safety",
            "resource_unit": "GPU_hours",
            "shared_cap": 120.0,
            "roles": [
                _role("foundation_train", "Foundation Training", ["Foundation"], [
                    _constraint("hc_found_min", "min_allocation", 38.0, "Foundation Training requires at least 38 GPU_hours for the scheduled continued-pretrain."),
                    _constraint("hc_found_ratio", "min_ratio_to_role", 1.2, "Foundation Training must receive at least 1.2 times the GPU_hours allocated to Safety Eval.", "safety_eval"),
                ], 50.0, 1.3),
                _role("rank_serve", "Ranking Serve", ["Ranking"], [
                    _constraint("hc_rank_min", "min_allocation", 28.0, "Ranking Serve requires at least 28 GPU_hours to hold the online SLO."),
                    _constraint("hc_rank_over_safety", "min_diff_over_role", 4.0, "Ranking Serve must receive at least 4 GPU_hours more than Safety Eval.", "safety_eval"),
                    _constraint("hc_rank_max", "max_allocation", 46.0, "Ranking Serve cannot exceed 46 GPU_hours this cycle."),
                ], 38.0, 1.1),
                _role("safety_eval", "Safety Eval", ["Safety"], [
                    _constraint("hc_safety_min", "min_allocation", 18.0, "Safety Eval requires at least 18 GPU_hours for commercial policy evaluation suites."),
                    _constraint("hc_safety_max", "max_allocation", 32.0, "Safety Eval cannot exceed 32 GPU_hours."),
                ], 24.0, 1.0),
            ],
            "conditional_exceptions": [
                _exception("exc_rank_surge", "rank_serve", "gt", 36.0, "safety_eval", "min_allocation", 22.0, "If Ranking Serve receives strictly more than 36 GPU_hours, Safety Eval must receive at least 22 GPU_hours to score the extra candidate set."),
                _exception("exc_found_cascade", "foundation_train", "gte", 48.0, "rank_serve", "max_allocation", 40.0, "If Foundation Training is allocated at least 48 GPU_hours, Ranking Serve cannot exceed 40 GPU_hours because the shared fabric is reserved."),
            ],
        },
        {
            "task_id": "v1_staff_hard_15",
            "seed": 1315,
            "domain": "project_staffing",
            "difficulty": "hard",
            "title": "Hard Staffing Coupling for Checkout, Mobile, and SRE",
            "resource_unit": "staff_days",
            "shared_cap": 96.0,
            "roles": [
                _role("checkout_core", "Checkout Core", ["Checkout"], [
                    _constraint("hc_chk_min", "min_allocation", 30.0, "Checkout Core needs at least 30 staff_days for the ledger migration."),
                    _constraint("hc_chk_ratio", "min_ratio_to_role", 1.25, "Checkout Core must receive at least 1.25 times the staff_days allocated to Mobile Client.", "mobile_client"),
                ], 40.0, 1.2),
                _role("mobile_client", "Mobile Client", ["Mobile"], [
                    _constraint("hc_mob_min", "min_allocation", 20.0, "Mobile Client needs at least 20 staff_days for the store-release train."),
                    _constraint("hc_mob_max", "max_allocation", 32.0, "Mobile Client cannot exceed 32 staff_days this sprint."),
                ], 26.0, 1.0),
                _role("sre_enable", "SRE Enablement", ["SRE"], [
                    _constraint("hc_sre_min", "min_allocation", 16.0, "SRE Enablement needs at least 16 staff_days for release automation."),
                    _constraint("hc_sre_over_mobile", "min_diff_over_role", -8.0, "SRE Enablement must stay within 8 staff_days of Mobile Client; the floor is Mobile Client minus 8.", "mobile_client"),
                    _constraint("hc_sre_max", "max_allocation", 28.0, "SRE Enablement cannot exceed 28 staff_days."),
                ], 22.0, 0.95),
            ],
            "conditional_exceptions": [
                _exception("exc_mobile_surge", "mobile_client", "gt", 26.0, "sre_enable", "min_allocation", 20.0, "If Mobile Client receives strictly more than 26 staff_days, SRE Enablement must receive at least 20 staff_days for the extra release trains."),
                _exception("exc_checkout_cascade", "checkout_core", "gte", 38.0, "mobile_client", "max_allocation", 26.0, "If Checkout Core is allocated at least 38 staff_days, Mobile Client cannot exceed 26 staff_days because the shared specialists are reserved."),
            ],
        },
        {
            "task_id": "v1_storage_hard_16",
            "seed": 1316,
            "domain": "commercial_storage",
            "difficulty": "hard",
            "title": "Hard Storage Coupling for Warehouse, Lake, and Archive",
            "resource_unit": "TB",
            "shared_cap": 160.0,
            "roles": [
                _role("finance_warehouse", "Finance Warehouse", ["Warehouse"], [
                    _constraint("hc_wh_min", "min_allocation", 48.0, "Finance Warehouse must receive at least 48 TB for audited ledgers."),
                    _constraint("hc_wh_ratio", "min_ratio_to_role", 1.1, "Finance Warehouse must receive at least 1.1 times the capacity allocated to Product Lake.", "product_lake"),
                ], 62.0, 1.2),
                _role("product_lake", "Product Lake", ["Lake"], [
                    _constraint("hc_lake_min", "min_allocation", 36.0, "Product Lake must receive at least 36 TB for the active event history."),
                    _constraint("hc_lake_max", "max_allocation", 58.0, "Product Lake cannot exceed 58 TB this quarter."),
                ], 46.0, 1.0),
                _role("cold_archive", "Cold Archive", ["Archive"], [
                    _constraint("hc_cold_min", "min_allocation", 24.0, "Cold Archive must receive at least 24 TB for legal hold."),
                    _constraint("hc_cold_over_lake", "min_diff_over_role", -20.0, "Cold Archive must stay within 20 TB of Product Lake; the floor is Product Lake minus 20.", "product_lake"),
                    _constraint("hc_cold_max", "max_allocation", 44.0, "Cold Archive cannot exceed 44 TB."),
                ], 34.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_lake_expand", "product_lake", "gt", 46.0, "cold_archive", "min_allocation", 30.0, "If Product Lake receives strictly more than 46 TB, Cold Archive must receive at least 30 TB to snapshot the expanded history."),
                _exception("exc_wh_cascade", "finance_warehouse", "gte", 60.0, "product_lake", "max_allocation", 48.0, "If Finance Warehouse is allocated at least 60 TB, Product Lake cannot exceed 48 TB because the shared array is reserved."),
            ],
        },
        {
            "task_id": "v1_budget_hard_17",
            "seed": 1317,
            "domain": "corporate_budget",
            "difficulty": "hard",
            "title": "Hard Budget Split with Ratio and Dual Exceptions",
            "resource_unit": "kUSD",
            "shared_cap": 108.0,
            "roles": [
                _role("revenue_ops", "Revenue Operations", ["RevOps"], [
                    _constraint("hc_rev_min", "min_allocation", 32.0, "Revenue Operations must receive at least 32 kUSD for billing-system vendors."),
                    _constraint("hc_rev_ratio", "min_ratio_to_role", 1.1, "Revenue Operations must receive at least 1.1 times the budget allocated to Customer Success.", "customer_success"),
                ], 42.0, 1.2),
                _role("customer_success", "Customer Success", ["CS"], [
                    _constraint("hc_cs_min", "min_allocation", 24.0, "Customer Success must receive at least 24 kUSD for renewal coverage."),
                    _constraint("hc_cs_max", "max_allocation", 38.0, "Customer Success cannot exceed 38 kUSD this quarter."),
                ], 32.0, 1.0),
                _role("enablement", "Sales Enablement", ["Enablement"], [
                    _constraint("hc_en_min", "min_allocation", 18.0, "Sales Enablement must receive at least 18 kUSD for curriculum vendors."),
                    _constraint("hc_en_over_cs", "min_diff_over_role", -10.0, "Sales Enablement must stay within 10 kUSD of Customer Success; the floor is Customer Success minus 10.", "customer_success"),
                    _constraint("hc_en_max", "max_allocation", 30.0, "Sales Enablement cannot exceed 30 kUSD."),
                ], 24.0, 0.9),
            ],
            "conditional_exceptions": [
                _exception("exc_cs_surge", "customer_success", "gt", 30.0, "enablement", "min_allocation", 22.0, "If Customer Success receives strictly more than 30 kUSD, Sales Enablement must receive at least 22 kUSD to train the expanded coverage team."),
                _exception("exc_rev_cascade", "revenue_ops", "gte", 40.0, "customer_success", "max_allocation", 32.0, "If Revenue Operations is allocated at least 40 kUSD, Customer Success cannot exceed 32 kUSD because the shared contractor pool is reserved."),
            ],
        },
        {
            "task_id": "v1_gpu_hard_18",
            "seed": 1318,
            "domain": "cloud_gpu_quota",
            "difficulty": "hard",
            "title": "Hard GPU Split for Vision, OCR, and Moderation",
            "resource_unit": "GPU_hours",
            "shared_cap": 130.0,
            "roles": [
                _role("vision_train", "Vision Training", ["Vision"], [
                    _constraint("hc_vis_min", "min_allocation", 40.0, "Vision Training requires at least 40 GPU_hours for the catalog embedding rebuild."),
                    _constraint("hc_vis_ratio", "min_ratio_to_role", 1.15, "Vision Training must receive at least 1.15 times the GPU_hours allocated to OCR Batch.", "ocr_batch"),
                ], 52.0, 1.2),
                _role("ocr_batch", "OCR Batch", ["OCR"], [
                    _constraint("hc_ocr_min", "min_allocation", 28.0, "OCR Batch requires at least 28 GPU_hours for invoice extraction."),
                    _constraint("hc_ocr_max", "max_allocation", 44.0, "OCR Batch cannot exceed 44 GPU_hours this week."),
                ], 36.0, 1.0),
                _role("moderation", "Content Moderation", ["Moderation"], [
                    _constraint("hc_mod_min", "min_allocation", 20.0, "Content Moderation requires at least 20 GPU_hours for policy classifiers."),
                    _constraint("hc_mod_over_ocr", "min_diff_over_role", -12.0, "Content Moderation must stay within 12 GPU_hours of OCR Batch; the floor is OCR Batch minus 12.", "ocr_batch"),
                    _constraint("hc_mod_max", "max_allocation", 36.0, "Content Moderation cannot exceed 36 GPU_hours."),
                ], 28.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_ocr_surge", "ocr_batch", "gt", 34.0, "moderation", "min_allocation", 24.0, "If OCR Batch receives strictly more than 34 GPU_hours, Content Moderation must receive at least 24 GPU_hours to review the extra extracted media."),
                _exception("exc_vis_cascade", "vision_train", "gte", 50.0, "ocr_batch", "max_allocation", 36.0, "If Vision Training is allocated at least 50 GPU_hours, OCR Batch cannot exceed 36 GPU_hours because the shared cluster is reserved."),
            ],
        },
        {
            "task_id": "v1_budget_deadlock_19",
            "seed": 1419,
            "domain": "corporate_budget",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock Budget with Cascading Unless Clauses",
            "resource_unit": "kUSD",
            "shared_cap": 86.0,
            "roles": [
                _role("ledger_core", "Ledger Core", ["Ledger"], [
                    _constraint("hc_led_min", "min_allocation", 34.0, "Ledger Core must receive at least 34 kUSD to keep close activities funded."),
                    _constraint("hc_led_over_risk", "min_diff_over_role", 7.0, "Ledger Core must receive at least 7 kUSD more than Risk Analytics.", "risk_analytics"),
                    _constraint("hc_led_max", "max_allocation", 37.0, "Ledger Core cannot exceed 37 kUSD."),
                ], 36.0, 1.3),
                _role("growth_lab", "Growth Lab", ["Growth"], [
                    _constraint("hc_glab_min", "min_allocation", 23.0, "Growth Lab must receive at least 23 kUSD for contracted experiments."),
                    _constraint("hc_glab_max", "max_allocation", 25.0, "Growth Lab cannot exceed 25 kUSD this cycle."),
                    _constraint("hc_glab_ratio", "min_ratio_to_role", 0.9, "Growth Lab must receive at least 0.9 times the budget allocated to Risk Analytics.", "risk_analytics"),
                ], 24.0, 1.0),
                _role("risk_analytics", "Risk Analytics", ["Risk"], [
                    _constraint("hc_risk_min", "min_allocation", 25.0, "Risk Analytics must receive at least 25 kUSD for model-monitoring vendors."),
                    _constraint("hc_risk_max", "max_allocation", 27.0, "Risk Analytics cannot exceed 27 kUSD."),
                ], 26.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_growth_unless", "growth_lab", "gt", 23.0, "ledger_core", "min_allocation", 36.0, "Unless Growth Lab stays at or below 23 kUSD, Ledger Core must receive at least 36 kUSD to absorb the extra reconciliation load."),
                _exception("exc_risk_cascade", "risk_analytics", "gte", 26.0, "growth_lab", "max_allocation", 24.0, "If Risk Analytics is allocated at least 26 kUSD, Growth Lab cannot exceed 24 kUSD because the shared analyst pool is reserved."),
            ],
        },
        {
            "task_id": "v1_gpu_deadlock_20",
            "seed": 1420,
            "domain": "cloud_gpu_quota",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock GPU Quota with Dual Trigger Traps",
            "resource_unit": "GPU_hours",
            "shared_cap": 90.0,
            "roles": [
                _role("index_rebuild", "Index Rebuild", ["Index"], [
                    _constraint("hc_idx_min", "min_allocation", 35.0, "Index Rebuild requires at least 35 GPU_hours for the nightly rebuild."),
                    _constraint("hc_idx_ratio", "min_ratio_to_role", 1.25, "Index Rebuild must receive at least 1.25 times the GPU_hours allocated to Query Serve.", "query_serve"),
                    _constraint("hc_idx_max", "max_allocation", 38.0, "Index Rebuild cannot exceed 38 GPU_hours this cycle."),
                ], 37.0, 1.3),
                _role("query_serve", "Query Serve", ["Query"], [
                    _constraint("hc_qry_min", "min_allocation", 26.0, "Query Serve requires at least 26 GPU_hours to hold the latency SLO."),
                    _constraint("hc_qry_max", "max_allocation", 28.0, "Query Serve cannot exceed 28 GPU_hours."),
                ], 27.0, 1.1),
                _role("policy_score", "Policy Score", ["Policy"], [
                    _constraint("hc_pol_min", "min_allocation", 23.0, "Policy Score requires at least 23 GPU_hours for commercial policy classifiers."),
                    _constraint("hc_pol_over_query", "min_diff_over_role", -3.0, "Policy Score must stay within 3 GPU_hours of Query Serve; the floor is Query Serve minus 3.", "query_serve"),
                    _constraint("hc_pol_max", "max_allocation", 26.0, "Policy Score cannot exceed 26 GPU_hours this week."),
                ], 24.0, 1.0),
            ],
            "conditional_exceptions": [
                _exception("exc_query_unless", "query_serve", "gt", 26.0, "index_rebuild", "min_allocation", 36.0, "Unless Query Serve stays at or below 26 GPU_hours, Index Rebuild must receive at least 36 GPU_hours to refresh the matching shards."),
                _exception("exc_policy_cascade", "policy_score", "gte", 24.0, "query_serve", "max_allocation", 27.0, "If Policy Score is allocated at least 24 GPU_hours, Query Serve cannot exceed 27 GPU_hours because the shared inference pool is reserved."),
            ],
        },
        {
            "task_id": "v1_staff_deadlock_21",
            "seed": 1421,
            "domain": "project_staffing",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock Staffing with Ratio and Cascade Caps",
            "resource_unit": "staff_days",
            "shared_cap": 76.0,
            "roles": [
                _role("billing_core", "Billing Core", ["Billing"], [
                    _constraint("hc_bill_min", "min_allocation", 29.0, "Billing Core needs at least 29 staff_days for the invoice rewrite."),
                    _constraint("hc_bill_ratio", "min_ratio_to_role", 1.25, "Billing Core must receive at least 1.25 times the staff_days allocated to Identity.", "identity_svc"),
                    _constraint("hc_bill_max", "max_allocation", 32.0, "Billing Core cannot exceed 32 staff_days this sprint."),
                ], 31.0, 1.2),
                _role("identity_svc", "Identity Service", ["Identity"], [
                    _constraint("hc_id_min", "min_allocation", 21.0, "Identity Service needs at least 21 staff_days for the SSO cutover."),
                    _constraint("hc_id_max", "max_allocation", 23.0, "Identity Service cannot exceed 23 staff_days."),
                ], 22.0, 1.0),
                _role("qa_gate", "QA Gate", ["QA"], [
                    _constraint("hc_qa_min", "min_allocation", 19.0, "QA Gate needs at least 19 staff_days for the shared release gate."),
                    _constraint("hc_qa_over_id", "min_diff_over_role", -2.0, "QA Gate must stay within 2 staff_days of Identity Service; the floor is Identity minus 2.", "identity_svc"),
                    _constraint("hc_qa_max", "max_allocation", 22.0, "QA Gate cannot exceed 22 staff_days this sprint."),
                ], 20.0, 0.95),
            ],
            "conditional_exceptions": [
                _exception("exc_id_unless", "identity_svc", "gt", 21.0, "billing_core", "min_allocation", 30.0, "Unless Identity Service stays at or below 21 staff_days, Billing Core must receive at least 30 staff_days to cover the extra cutover defects."),
                _exception("exc_qa_cascade", "qa_gate", "gte", 20.0, "identity_svc", "max_allocation", 22.0, "If QA Gate is allocated at least 20 staff_days, Identity Service cannot exceed 22 staff_days because the shared specialists are reserved."),
            ],
        },
        {
            "task_id": "v1_storage_deadlock_22",
            "seed": 1422,
            "domain": "commercial_storage",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock Storage Plan with Dual Capacity Traps",
            "resource_unit": "TB",
            "shared_cap": 110.0,
            "roles": [
                _role("ledger_store", "Ledger Store", ["Ledger"], [
                    _constraint("hc_ls_min", "min_allocation", 44.0, "Ledger Store must receive at least 44 TB for audited retention."),
                    _constraint("hc_ls_over_media", "min_diff_over_role", 10.0, "Ledger Store must receive at least 10 TB more than Media Cache.", "media_cache"),
                    _constraint("hc_ls_max", "max_allocation", 48.0, "Ledger Store cannot exceed 48 TB this quarter."),
                ], 46.0, 1.2),
                _role("media_cache", "Media Cache", ["Media"], [
                    _constraint("hc_mc_min", "min_allocation", 31.0, "Media Cache must receive at least 31 TB for the active catalog."),
                    _constraint("hc_mc_max", "max_allocation", 34.0, "Media Cache cannot exceed 34 TB."),
                ], 32.0, 1.0),
                _role("dr_replica", "DR Replica", ["DR", "Replica"], [
                    _constraint("hc_dr_min", "min_allocation", 29.0, "DR Replica must receive at least 29 TB for the contracted recovery point."),
                    _constraint("hc_dr_ratio", "min_ratio_to_role", 0.9, "DR Replica must receive at least 0.9 times the capacity allocated to Media Cache.", "media_cache"),
                    _constraint("hc_dr_max", "max_allocation", 32.0, "DR Replica cannot exceed 32 TB this quarter."),
                ], 31.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_media_unless", "media_cache", "gt", 31.0, "ledger_store", "min_allocation", 46.0, "Unless Media Cache stays at or below 31 TB, Ledger Store must receive at least 46 TB to snapshot the expanded catalog."),
                _exception("exc_dr_cascade", "dr_replica", "gte", 31.0, "media_cache", "max_allocation", 32.0, "If DR Replica is allocated at least 31 TB, Media Cache cannot exceed 32 TB because the shared array is reserved."),
            ],
        },
        {
            "task_id": "v1_budget_deadlock_23",
            "seed": 1423,
            "domain": "corporate_budget",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock Shared Audit and Growth Budget",
            "resource_unit": "kUSD",
            "shared_cap": 78.0,
            "roles": [
                _role("audit_ctrl", "Audit Controls", ["Audit"], [
                    _constraint("hc_aud_min", "min_allocation", 29.0, "Audit Controls must receive at least 29 kUSD for the external assessment."),
                    _constraint("hc_aud_ratio", "min_ratio_to_role", 1.2, "Audit Controls must receive at least 1.2 times the budget allocated to Partner Growth.", "partner_growth"),
                    _constraint("hc_aud_max", "max_allocation", 32.0, "Audit Controls cannot exceed 32 kUSD this cycle."),
                ], 31.0, 1.2),
                _role("partner_growth", "Partner Growth", ["Partner"], [
                    _constraint("hc_pg_min", "min_allocation", 22.0, "Partner Growth must receive at least 22 kUSD for contracted co-sell programs."),
                    _constraint("hc_pg_max", "max_allocation", 24.0, "Partner Growth cannot exceed 24 kUSD."),
                ], 23.0, 1.0),
                _role("rev_assure", "Revenue Assurance", ["Assurance"], [
                    _constraint("hc_ra_min", "min_allocation", 21.0, "Revenue Assurance must receive at least 21 kUSD for leakage monitoring."),
                    _constraint("hc_ra_over_partner", "min_diff_over_role", -2.0, "Revenue Assurance must stay within 2 kUSD of Partner Growth; the floor is Partner Growth minus 2.", "partner_growth"),
                    _constraint("hc_ra_max", "max_allocation", 23.0, "Revenue Assurance cannot exceed 23 kUSD this cycle."),
                ], 22.0, 1.1),
            ],
            "conditional_exceptions": [
                _exception("exc_partner_unless", "partner_growth", "gt", 22.0, "audit_ctrl", "min_allocation", 30.0, "Unless Partner Growth stays at or below 22 kUSD, Audit Controls must receive at least 30 kUSD to review the extra co-sell contracts."),
                _exception("exc_assure_cascade", "rev_assure", "gte", 22.0, "partner_growth", "max_allocation", 23.0, "If Revenue Assurance is allocated at least 22 kUSD, Partner Growth cannot exceed 23 kUSD because the shared analyst pool is reserved."),
            ],
        },
        {
            "task_id": "v1_staff_deadlock_24",
            "seed": 1424,
            "domain": "project_staffing",
            "difficulty": "near_deadlock",
            "title": "Near-Deadlock Capacity for Search, Ads, and Trust",
            "resource_unit": "staff_days",
            "shared_cap": 72.0,
            "roles": [
                _role("search_core", "Search Core", ["Search"], [
                    _constraint("hc_sc_min", "min_allocation", 27.0, "Search Core needs at least 27 staff_days for the ranking rewrite."),
                    _constraint("hc_sc_ratio", "min_ratio_to_role", 1.25, "Search Core must receive at least 1.25 times the staff_days allocated to Ads Delivery.", "ads_delivery"),
                    _constraint("hc_sc_max", "max_allocation", 30.0, "Search Core cannot exceed 30 staff_days this sprint."),
                ], 29.0, 1.2),
                _role("ads_delivery", "Ads Delivery", ["Ads"], [
                    _constraint("hc_ad_min", "min_allocation", 20.0, "Ads Delivery needs at least 20 staff_days for the auction patch."),
                    _constraint("hc_ad_max", "max_allocation", 22.0, "Ads Delivery cannot exceed 22 staff_days."),
                ], 21.0, 1.0),
                _role("trust_ops", "Trust Operations", ["Trust"], [
                    _constraint("hc_to_min", "min_allocation", 18.0, "Trust Operations needs at least 18 staff_days for policy tooling."),
                    _constraint("hc_to_over_ads", "min_diff_over_role", -2.0, "Trust Operations must stay within 2 staff_days of Ads Delivery; the floor is Ads Delivery minus 2.", "ads_delivery"),
                    _constraint("hc_to_max", "max_allocation", 21.0, "Trust Operations cannot exceed 21 staff_days this sprint."),
                ], 19.0, 0.95),
            ],
            "conditional_exceptions": [
                _exception("exc_ads_unless", "ads_delivery", "gt", 20.0, "search_core", "min_allocation", 28.0, "Unless Ads Delivery stays at or below 20 staff_days, Search Core must receive at least 28 staff_days to absorb the extra ranking load."),
                _exception("exc_trust_cascade", "trust_ops", "gte", 19.0, "ads_delivery", "max_allocation", 21.0, "If Trust Operations is allocated at least 19 staff_days, Ads Delivery cannot exceed 21 staff_days because the shared specialists are reserved."),
            ],
        },
    ]


def main() -> None:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    payloads = suite_payloads()
    if len(payloads) != 24:
        raise SystemExit(f"Expected 24 suite tasks, found {len(payloads)}.")
    difficulties = {"easy": 0, "medium": 0, "hard": 0, "near_deadlock": 0}
    for payload in payloads:
        solved = attach_solved_baseline(payload)
        task = TaskSpec.model_validate(solved)
        target_alloc = {role.role_id: role.soft_preference.target for role in task.roles}
        if sum(target_alloc.values()) <= task.shared_cap:
            raise SystemExit(f"{task.task_id} still lets every role receive its target.")
        optima = welfare_optima(task)
        if len(optima) != 1:
            raise SystemExit(
                f"{task.task_id} has {len(optima)} welfare optima; the reference must be unique."
            )
        feasible = count_feasible_allocations(task)
        if feasible < 1:
            raise SystemExit(f"{task.task_id} has no feasible allocation.")
        if task.difficulty == "near_deadlock" and feasible > 40:
            raise SystemExit(
                f"{task.task_id} is not tight enough for near_deadlock: {feasible} feasible points."
            )
        difficulties[str(task.difficulty)] += 1
        path = SUITE_DIR / f"{task.task_id}.json"
        path.write_text(json.dumps(solved, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        print(f"{task.task_id}: feasible={feasible} welfare={task.reference_baseline.social_welfare}")
    if difficulties != {"easy": 6, "medium": 6, "hard": 6, "near_deadlock": 6}:
        raise SystemExit(f"Unexpected difficulty counts: {difficulties}")


if __name__ == "__main__":
    main()
