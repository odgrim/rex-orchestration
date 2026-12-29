export const meta = {
  name: 'run-briefs',
  description: 'Run subagents in parallel, one for each brief file. args: {"briefs": ["<path>", ...]}, and "model" to run them all on another model',
  phases: [{ title: 'Run', detail: 'one subagent per brief, of the type its file name ends in' }],
}

const { briefs, model } = typeof args === 'string' ? JSON.parse(args) : args

phase('Run')
const reports = await parallel(
  briefs.map((path) => () => {
    const [, name, type] = path.match(/([^/]+-([a-z]+))\.md$/)
    return agent(`Read ${path} and do it.`, { agentType: `rex-team:${type}`, label: name, ...(model && { model }) })
  }),
)
return briefs.map((brief, i) => ({
  brief,
  report: reports[i] || 'NO REPORT. It ran out of turns or failed, so its work is unfinished and unchecked.',
}))
