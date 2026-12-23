import type {
  ManualCase,
  CommandReport,
  ClientReport,
  VerifiedStep,
} from "../manual/repository";

export function renderArgument(value: string | { ref: string }) {
  if (typeof value !== "string") return `<captured:${value.ref}>`;
  return /^[a-zA-Z0-9_.:*+><=-]+$/.test(value) ? value : JSON.stringify(value);
}

function exampleTranscript(steps: VerifiedStep[], archived: boolean) {
  return steps
    .flatMap((step) => {
      const connection = step.connection ?? "default";
      if (step.iterations) {
        const first = step.iterations[0],
          last = step.iterations.at(-1)!;
        return [
          `# ${connection}: SCAN cursor loop (${step.iterations.length} requests)`,
          `> ${first.argv.map(renderArgument).join(" ")}`,
          JSON.stringify(first.actual),
          `# Continue with each returned cursor until it is "0".`,
          ...(step.iterations.length > 2
            ? [
                `# ${step.iterations.length - 2} intermediate replies${archived ? " in the downloadable receipt" : " omitted"}.`,
              ]
            : []),
          `> ${last.argv.map(renderArgument).join(" ")}`,
          JSON.stringify(last.actual),
          `# Combined keys: ${JSON.stringify(step.actual)}`,
        ];
      }
      return [
        `# connection: ${connection}`,
        step.read
          ? "# receive pushed message"
          : `> ${step.argv!.map(renderArgument).join(" ")}`,
        JSON.stringify(step.actual),
        ...(step.capture
          ? [`# Capture these exact bytes as ${step.capture}.`]
          : []),
      ];
    })
    .join("\n");
}

// The site needs the visible example and diagnostics only. In particular,
// do not copy per-step assertions, full cursor traversals or process logs.
export function displayExamples(
  cases: ManualCase[],
  commands: CommandReport,
  clients: ClientReport,
  archived = false,
) {
  const byName = new Map(commands.commands.map((c) => [c.name, c]));
  return {
    commands: cases.map(({ name, group, scope }) => {
      const { steps } = byName.get(name)!;
      return {
        name,
        group,
        scope,
        transcript: exampleTranscript(steps, archived),
        ...(steps.some((s) => s.capture) ? { capture: true } : {}),
      };
    }),
    unsupported: commands.unsupported.map(({ argv, actual }) => ({
      argv,
      actual: { error: actual.error },
    })),
    clients: clients.clients.map(({ id, status, checks }) => ({
      id,
      status,
      checks,
    })),
    shutdownProbes: clients.shutdownProbes.map(({ id, outcome }) => ({
      id,
      outcome,
    })),
  };
}

export type DisplayExamples = ReturnType<typeof displayExamples>;
