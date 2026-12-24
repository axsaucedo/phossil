"""Which event types and fields do Copilot session files hold? Prints fixed names and counts only.

usage: python3 -I shape.py [days]
Names come from github/copilot-sdk nodejs/src/generated/session-events.ts. Anything else is counted as "other".
"""
import collections, json, os, sys, time

ROOT = os.path.expanduser("~/.copilot/session-state")
TYPES = set("""session.start session.resume session.shutdown session.error session.info session.warning session.idle
session.model_change session.mode_changed session.plan_changed session.permissions_changed session.context_changed
session.compaction_start session.compaction_complete session.truncation session.usage_info session.usage_checkpoint
session.usage_record session.snapshot_rewind session.handoff session.task_complete session.title_changed
session.workspace_file_changed session.todos_changed session.background_tasks_changed session.skills_loaded
session.tools_updated session.custom_agents_updated session.remote_steerable_changed session.binary_asset
session.autopilot_objective_changed session.autopilot_stopped session.managed_settings_resolved
session.schedule_created session.schedule_cancelled session.schedule_rearmed session.context_cleared
session.session_limits_changed session.auto_mode_resolved session.extensions_loaded session.mcp_servers_loaded
session.custom_notification session.mode_notice_delivered session.completion_receipt session.permission_recovery
user.message assistant.message assistant.turn_start assistant.turn_end assistant.intent assistant.reasoning
assistant.usage assistant.message_start assistant.idle tool.execution_start tool.execution_complete
tool.execution_progress tool.execution_partial_result tool.user_requested tool.shell_output tool_search.activated
permission.requested permission.completed permission.carried_forward user_input.requested user_input.completed
elicitation.requested elicitation.completed exit_plan_mode.requested exit_plan_mode.completed subagent.started
subagent.completed subagent.failed subagent.selected subagent.deselected subagent.configured skill.invoked
hook.start hook.end hook.progress system.message system.notification abort model.call_failure model.call_finished
external_tool.requested external_tool.completed command.queued command.execute command.completed
pending_messages.modified instruction.update human_response.recorded capabilities.changed commands.changed""".split())
FIELDS = set("""id parentId timestamp type data agentId ephemeral sessionId copilotVersion producer version startTime context
cwd gitRoot repository branch hostType headCommit baseCommit repositoryHost selectedModel reasoningEffort alreadyInUse
remoteSteerable detachedFromSpawningParentSessionId contextTier eventCount resumeTime sessionWasActive
continuePendingWork eventsFileSizeBytes content transformedContent source agentMode interactionId attachments
delivery parentAgentTaskId isAutopilotContinuation messageId model toolRequests outputTokens inputTokens
cacheReadTokens cacheWriteTokens reasoningTokens requestId apiCallId serviceRequestId turnId phase parentToolCallId
encryptedContent reasoningOpaque reasoningText reasoningId reasoningSummary toolCallId toolName arguments
mcpServerName mcpToolName mcpServerDisplayName mcpConfigServerName mcpTransport mcpConfigSource shellToolInfo
toolDescription displayVerbatim workingDirectory programToolCallId readOnly success error result isUserRequested
sandboxed toolTelemetry shellExecution fileEdits causalDependencies permissionRequest promptRequest resolvedByHook
decisionSource reason originatingMessageId agentName agentDisplayName agentDescription agentType executionMode
durationMs totalTokens totalToolCalls tokenDetails modelMetrics agentMetrics shutdownType codeChanges
currentModel currentTokens conversationTokens systemTokens toolDefinitionsTokens totalApiDurationMs totalNanoAiu
totalPremiumRequests sessionStartTime errorReason errorType errorCode statusCode message providerCallId stack infoType
warningType url hookInvocationId hookType input output kind name path allowedTools trigger description
pluginName pluginVersion newModel previousModel previousReasoningEffort cause newMode previousMode operation
summary aborted role metadata usage answer wasFreeform question choices allowFreeform interrupt
reasoningBlocks clientTurnId rte agentAuthored server_tools serverTools""".split())


def files(days):
    cut = time.time() - days * 86400
    for e in os.scandir(ROOT):
        p = os.path.join(e.path, "events.jsonl") if e.is_dir() else e.path if e.name.endswith(".jsonl") else ""
        if p and os.path.exists(p) and os.path.getmtime(p) >= cut:
            yield p


if __name__ == "__main__":
    kinds, fields = collections.Counter(), collections.defaultdict(collections.Counter)
    versions, bad, size, n = set(), 0, 0, 0
    for p in files(int(sys.argv[1]) if len(sys.argv) > 1 else 30):
        n += 1
        size += os.path.getsize(p)
        for line in open(p, encoding="utf-8", errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            k = r.get("type") if r.get("type") in TYPES else "other"
            d = r.get("data") if isinstance(r.get("data"), dict) else {}
            if d.get("copilotVersion"):
                versions.add(d["copilotVersion"])
            kinds[k] += 1
            for f in d:
                fields[k][f if f in FIELDS else "other"] += 1
            for f in r:
                fields["(top)"][f if f in FIELDS else "other"] += 1
    print("files", n, "MB", size >> 20, "versions", len(versions), "bad lines", bad)
    for k, c in kinds.most_common():
        print(c, k, dict(fields[k].most_common()))
    print("(top)", dict(fields["(top)"]))
