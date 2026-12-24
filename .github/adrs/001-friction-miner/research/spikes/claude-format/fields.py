"""Which fields does each record type carry? Prints names from fixed lists only, the rest as "other"."""
from collections import Counter, defaultdict

from common import blocks, files, records, show, version_of

TYPES = set("""user assistant system attachment progress summary file-history-snapshot file-history-delta queue-operation
last-prompt custom-title ai-title agent-name agent-setting agent-color permission-mode mode pr-link tag worktree-state
content-replacement attribution-snapshot cost-state bridge-session task-summary started result invoked_skills
context-collapse-commit context-collapse-snapshot speculation-accept""".split())
KEYS = set("""type uuid parentUuid logicalParentUuid sessionId timestamp cwd gitBranch version userType entrypoint isSidechain
agentId message requestId toolUseResult sourceToolAssistantUUID sourceToolUseID toolUseID parentToolUseID isMeta
isCompactSummary isVisibleInTranscriptOnly promptId promptSource turnOrigin origin permissionMode slug isApiErrorMessage
error errorDetails apiErrorStatus toolDenialKind toolDenialUnanswered interruptedMessageId subtype content level
durationMs messageCount hookCount hookInfos hookErrors preventedContinuation stopReason hasOutput compactMetadata
microcompactMetadata attachment data operation prompt snapshot messageId isSnapshotUpdate sessionKind sessionName
effort attributionSkill attributionPlugin attributionMcpServer attributionMcpTool attributionAgent forkedFrom teamName
agentName imagePasteIds planContent mcpMeta queuePriority interruptedByShutdown interruptedByCancel interruptedBySystem
toolCallEnded ranByToolUseId turnCompanion summarizeMetadata url retryInMs retryAttempt maxRetries cause""".split())
RESULT_KEYS = set("""stdout stderr interrupted isImage noOutputExpected returnCodeInterpretation backgroundTaskId
backgroundedByUser assistantAutoBackgrounded persistedOutputPath persistedOutputSize dangerouslyDisableSandbox
gitOperation staleReadFileStateHint timedOut timeoutMs code status agentId agentType isAsync outputFile description prompt content
totalDurationMs totalTokens totalToolUseCount usage toolStats resolvedModel canReadOutputFile task task_id task_type
filePath oldString newString originalFile structuredPatch userModified replaceAll type file numFiles filenames
durationMs truncated bytes codeText result url questions answers success commandName allowedTools message
retrieval_status matches query total_deferred_tools taskId persistent""".split())
SUBTYPES = set("""stop_hook_summary turn_duration away_summary compact_boundary microcompact_boundary local_command
api_error informational scheduled_task_fire bridge_status memory_saved agents_killed permission_retry
model_refusal_fallback thinking""".split())
ATTACH = set("""queued_command task_reminder todo_reminder edited_text_file file directory skill_listing invoked_skills
hook_success hook_non_blocking_error hook_blocking_error hook_cancelled hook_additional_context hook_permission_decision
hook_stopped_continuation hook_system_message deferred_tools_delta mcp_instructions_delta agent_listing_delta date_change
plan_mode plan_mode_exit auto_mode auto_mode_exit nested_memory diagnostics command_permissions task_status
ultrathink_effort compact_file_reference budget_usd token_usage output_style critical_system_reminder plan_file_reference
queued_prompt goal_status total_tokens_reminder""".split())
VALUES = {
    "origin.kind": set("""human auto-continuation coordinator plugin unclassified slack-ping peer observer
observer-activity voice-call channel task-notification""".split()),
    "promptSource": set("typed queued suggestion sdk system user human cli paste voice".split()),
    "turnOrigin": set("human user scheduled system sdk auto-continuation task-notification peer channel queued".split()),
    "toolDenialKind": set("""automode-blocked automode-parsing-error automode-unavailable permission-rule user-rejected
cancelled interrupted""".split()),
    "entrypoint": set("cli sdk-cli sdk-py sdk-ts claude-vscode claude-desktop remote mcp".split()),
    "userType": {"external", "ant"},
}
per_type = defaultdict(Counter)
types, results, subtypes, attach, versions, bad = (Counter() for _ in range(6))
values = defaultdict(Counter)
for path, _, sub in files():
    for rec in records(path, bad):
        kind = rec.get("type")
        types[str(kind)] += 1
        for key in rec:
            per_type[kind][key] += 1
        if version_of(rec):
            versions[version_of(rec)] += 1
        for name in VALUES:
            v = rec.get(name.split(".")[0])
            if name == "origin.kind":
                v = v.get("kind") if isinstance(v, dict) else None
            if v is not None:
                values[name][str(v)] += 1
        if isinstance(rec.get("toolUseResult"), dict):
            for key in rec["toolUseResult"]:
                results[key] += 1
        if kind == "system":
            subtypes[str(rec.get("subtype"))] += 1
        if isinstance(rec.get("attachment"), dict):
            attach[str(rec["attachment"].get("type"))] += 1
print("versions seen:", len(versions), "| unreadable lines:", sum(bad.values()))
show("record types", types, TYPES)
for kind in ("user", "assistant", "system", "attachment", "progress"):
    show(f"keys of {kind}", per_type[kind], KEYS)
    print("  distinct names not on the list:", len(set(per_type[kind]) - KEYS))
show("keys of toolUseResult", results, RESULT_KEYS)
show("system subtypes", subtypes, SUBTYPES)
show("attachment types", attach, ATTACH)
for name, counter in values.items():
    show(name, counter, VALUES[name])
