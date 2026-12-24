"""Which record kinds and fields do Codex session files hold? Prints fixed names and counts only.

usage: python3 -I shape.py [days]
Names come from openai/codex codex-rs/protocol and codex-rs/rollout. Anything else is counted as "other".
"""
import collections, json, os, sys, time

ROOT = os.path.expanduser("~/.codex/sessions")
KINDS = set("""session_meta turn_context response_item event_msg compacted world_state token_usage_record
retained_context security_risk_score dynamic_tools_updated realtime_item inter_agent_communication
message agent_message reasoning local_shell_call function_call function_call_output custom_tool_call
custom_tool_call_output tool_search_call tool_search_output web_search_call image_generation_call compaction
context_compaction additional_tools configuration_update ghost_snapshot token_count turn_aborted task_started
task_complete turn_started turn_complete user_message agent_reasoning agent_reasoning_raw_content
exec_command_end patch_apply_end mcp_tool_call_end web_search_end error context_compacted item_completed
thread_rolled_back thread_goal_updated thread_settings_applied sub_agent_activity entered_review_mode
exited_review_mode image_generation_end view_image_tool_call collab_agent_spawn_end collab_waiting_end
collab_agent_interaction_end collab_close_end collab_resume_end dynamic_tool_call_request
dynamic_tool_call_response raw_response_completed""".split())
FIELDS = set("""type payload timestamp ordinal metadata id session_id forked_from_id parent_thread_id cwd originator
cli_version source thread_source agent_nickname agent_role agent_path git model_provider base_instructions
dynamic_tools memory_mode history_mode context_window turn_id root_turn_id model effort approval_policy
sandbox_policy permission_profile approvals_reviewer role content phase call_id name namespace arguments input
output status success exit_code duration completed_at started_at completed_at_ms duration_ms reason error
last_agent_message info rate_limits message images local_images text_elements stdout stderr aggregated_output
formatted_output changes invocation result command parsed_cmd process_id item kind summary
encrypted_content internal_chat_message_metadata_passthrough action query execution tools author recipient
time_to_first_token_ms codex_error_info replacement_history current_date timezone personality
collaboration_mode truncation_policy usage response_id auto_review client_id""".split())


def files(days):
    cut = time.time() - days * 86400
    for d, _, names in os.walk(ROOT):
        for n in names:
            p = os.path.join(d, n)
            if os.path.getmtime(p) >= cut:
                yield p


def known(name, allowed):
    return name if name in allowed else "other"


if __name__ == "__main__":
    kinds, fields = collections.Counter(), collections.defaultdict(collections.Counter)
    suffix, versions, bad, size = collections.Counter(), set(), 0, 0
    for p in files(int(sys.argv[1]) if len(sys.argv) > 1 else 30):
        suffix[".jsonl" if p.endswith(".jsonl") else ".jsonl.zst" if p.endswith(".zst") else "other"] += 1
        if not p.endswith(".jsonl"):
            continue
        size += os.path.getsize(p)
        for line in open(p, encoding="utf-8", errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            pay = r.get("payload")
            pay = pay if isinstance(pay, dict) else {}
            k = known(r.get("type"), KINDS)
            if k in ("response_item", "event_msg"):
                k += "/" + known(pay.get("type"), KINDS)
            if k == "session_meta":
                versions.add(pay.get("cli_version"))
            kinds[k] += 1
            for f in pay:
                fields[k][known(f, FIELDS)] += 1
            for f in r:
                fields["(top)"][known(f, FIELDS)] += 1
    print("files", dict(suffix), "MB", size >> 20, "versions", len(versions), "bad lines", bad)
    for k, n in kinds.most_common():
        print(n, k, dict(fields[k].most_common()))
    print("(top)", dict(fields["(top)"]))
