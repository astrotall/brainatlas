import type { Plugin, Rule, UserConfig } from '@commitlint/types';
import { RuleConfigSeverity } from '@commitlint/types';

const SCOPES = [
  'web',
  'ui',
  'atlas',
  'api',
  'reviews',
  'stats',
  'i18n',
  'deps',
  'ci',
  'docs',
  'infra',
];

const HEADER_MAX_LENGTH = 72;

const JIRA_PROJECT = 'BRA';

const ANY_CASE_KEY = new RegExp(`\\b${JIRA_PROJECT}-?\\d+\\b`, 'gi');

const FOOTER_KEY_LINE = new RegExp(`^${JIRA_PROJECT}-\\d+$`);

const RULE = {
  KEY_NOT_IN_HEADER: 'jira-key-not-in-header',
  KEY_FORMAT: 'jira-key-format',
} as const;

const keyNotInHeader: Rule = ({ header }) => [
  header === null || header.match(ANY_CASE_KEY) === null,
  `put the Jira key on its own footer line (${JIRA_PROJECT}-<number>), not in the subject`,
];

const isMalformedKeyLine = (line: string): boolean =>
  line.match(ANY_CASE_KEY) !== null && !FOOTER_KEY_LINE.test(line.trim());

const keyFormat: Rule = ({ body, footer }) => {
  const lines = [body, footer].flatMap((section) => (section === null ? [] : section.split('\n')));
  return [
    !lines.some(isMalformedKeyLine),
    `a Jira key stands alone on its line, uppercase with a dash: ${JIRA_PROJECT}-6, not bra-6, Bra6 or "see BRA-6"`,
  ];
};

const jiraPlugin: Plugin = {
  rules: {
    [RULE.KEY_NOT_IN_HEADER]: keyNotInHeader,
    [RULE.KEY_FORMAT]: keyFormat,
  },
};

const config: UserConfig = {
  extends: ['@commitlint/config-conventional'],
  plugins: [jiraPlugin],
  rules: {
    'header-max-length': [RuleConfigSeverity.Error, 'always', HEADER_MAX_LENGTH],
    'scope-enum': [RuleConfigSeverity.Error, 'always', SCOPES],
    [RULE.KEY_NOT_IN_HEADER]: [RuleConfigSeverity.Error, 'always'],
    [RULE.KEY_FORMAT]: [RuleConfigSeverity.Error, 'always'],
  },
};

export default config;
