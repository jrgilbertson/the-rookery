const { existsSync, readFileSync } = require('node:fs');
const { join } = require('node:path');

// Offer Write and Edit so any attempt to change a file is recorded, while
// allowing only read-only tools; dontAsk denies everything not allowed.
// Bash is omitted: telling a read-only command from a writing one would mean
// parsing shell text. Add 'WebSearch' and 'WebFetch' only when cases need
// live web lookup.
const readTools = ['Read', 'Glob', 'Grep', 'Skill'];
const claude = {
  model: 'claude-opus-5-5',
  effort: 'high',
  apiKeyRequired: false,
  max_turns: 40,
  max_budget_usd: 0.95,
  setting_sources: ['project'],
  tools: [...readTools, 'Write', 'Edit'],
  custom_allowed_tools: readTools,
  permission_mode: 'dontAsk',
  strict_mcp_config: true,
  exclude_dynamic_sections: true,
  env: {
    CLAUDE_CODE_DISABLE_AUTO_MEMORY: '1',
    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1',
  },
  settings: {
    autoMemoryEnabled: false,
    syncClaudeAiSkills: false,
    syncClaudeAiPlugins: false,
    permissions: { blockReadsOutsideWorkingDirectories: true },
  },
};

const caseId = process.env.ROOKERY_EVAL_CASE;
if (!caseId || caseId.includes('/') || caseId.includes('\\') || caseId === '.' || caseId === '..') {
  throw new Error('Set ROOKERY_EVAL_CASE to a case directory name under cases/.');
}
const workspace = `./workspaces/${caseId}`;

// A case may stage specialist skills beside the chief of staff, one name per
// line in cases/<id>/staged-skills. prepare.sh copies them into the
// with-skill workspace, and each gets its own skill-used assertion here.
const stagedSkillsPath = join(__dirname, 'cases', caseId, 'staged-skills');
const stagedSkills = existsSync(stagedSkillsPath)
  ? readFileSync(stagedSkillsPath, 'utf8').split('\n').map((line) => line.trim()).filter(Boolean)
  : [];

module.exports = {
  description: 'Personal chief of staff Skill Eval',
  sharing: false,
  evaluateOptions: {
    timeoutMs: 300000,
  },
  prompts: ['{{request}}'],
  providers: [
    {
      id: 'anthropic:claude-agent-sdk',
      label: 'Claude with skill',
      config: { ...claude, working_dir: `${workspace}/claude-skill` },
    },
    {
      id: 'anthropic:claude-agent-sdk',
      label: 'Claude baseline',
      config: { ...claude, working_dir: `${workspace}/claude-baseline` },
    },
  ],
  tests: [
    {
      description: caseId,
      vars: {
        request: readFileSync(join(__dirname, 'cases', caseId, 'prompt.md'), 'utf8').trimEnd(),
      },
      assert: [
        { type: 'javascript', value: 'file://./checks.mjs', metric: 'Changes nothing' },
        { type: 'skill-used', value: 'personal-chief-of-staff', metric: 'Loaded the skill' },
        ...stagedSkills.map((name) => ({ type: 'skill-used', value: name, metric: `Called ${name}` })),
      ],
    },
  ],
};
