# Traces and logs

Strands Agents creates OpenTelemetry traces and metrics. The command `opentelemetry-instrument` from `aws-opentelemetry-distro` exports them, so the code has no export setup. An agent that starts without this command, for example on your computer, sends no traces.

The Dockerfile that `agentcore configure` creates uses this command. If you write your own Dockerfile, copy `src/` to the working directory and use the same command:

```dockerfile
CMD ["opentelemetry-instrument", "python", "-m", "orchestrator"]
```

## Turn on CloudWatch Transaction Search

You do this one time for an AWS account:

1. Open the [CloudWatch console](https://console.aws.amazon.com/cloudwatch/).
2. Open **Settings**, then **Account**, then **X-Ray traces**.
3. In **Transaction Search**, select **View settings**, then **Edit**.
4. Select **Enable Transaction Search** and set the percentage of traces to index.
5. Save, and wait until **Ingest OpenTelemetry spans** is **Enabled**.

AgentCore creates the log group of an agent. To send logs to another place, open the agent in the AgentCore console and use **Log delivery**.

## Private data

The code does not log questions and answers. The traces of Strands Agents can contain them. Set the access to the traces and their retention for this.

More information: [AgentCore Observability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-get-started.html).
