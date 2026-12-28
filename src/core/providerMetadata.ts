import type {AccountApp, CanonicalQuotaWindow, ProviderInstance, ProviderKind} from './types.js';

interface ProviderMetadata {
    label: string;
    quotaWindows: CanonicalQuotaWindow[];
    localHistorySupported: boolean;
    apps: readonly [AccountApp, ...AccountApp[]];
    measure: 'limits' | 'balance';
}

const PROVIDER_METADATA: Record<ProviderKind, ProviderMetadata> = {
    codex: {
        label: 'Codex',
        quotaWindows: ['five-hour', 'weekly'],
        localHistorySupported: true,
        apps: ['codex-cli', 'opencode'],
        measure: 'limits',
    },
    claude: {
        label: 'Claude',
        quotaWindows: ['five-hour', 'weekly'],
        localHistorySupported: true,
        apps: ['claude-code', 'opencode'],
        measure: 'limits',
    },
    kiro: {
        label: 'Kiro',
        quotaWindows: ['monthly'],
        localHistorySupported: false,
        apps: ['kiro-cli'],
        measure: 'limits',
    },
    antigravity: {
        label: 'Antigravity',
        quotaWindows: ['five-hour', 'weekly'],
        localHistorySupported: false,
        apps: ['antigravity'],
        measure: 'limits',
    },
    copilot: {
        label: 'Copilot',
        quotaWindows: ['monthly'],
        localHistorySupported: false,
        apps: ['github-cli', 'copilot-cli', 'opencode'],
        measure: 'limits',
    },
    'opencode-go': {
        label: 'OpenCode Go',
        quotaWindows: ['five-hour', 'weekly', 'monthly'],
        localHistorySupported: false,
        apps: ['opencode'],
        measure: 'limits',
    },
    deepseek: {
        label: 'DeepSeek',
        quotaWindows: [],
        localHistorySupported: false,
        apps: ['keyring', 'opencode', 'claude-settings'],
        measure: 'balance',
    },
    kimi: {
        label: 'Kimi Code',
        quotaWindows: ['five-hour', 'weekly', 'monthly'],
        localHistorySupported: false,
        apps: ['kimi-cli', 'opencode'],
        measure: 'limits',
    },
    cursor: {
        label: 'Cursor',
        quotaWindows: ['monthly'],
        localHistorySupported: false,
        apps: ['cursor', 'cursor-agent'],
        measure: 'limits',
    },
    mistral: {
        label: 'Mistral',
        quotaWindows: ['five-hour', 'weekly', 'monthly'],
        localHistorySupported: false,
        apps: ['vibe', 'opencode'],
        measure: 'limits',
    },
};

export function providerMetadata(kind: ProviderKind): ProviderMetadata {
    return PROVIDER_METADATA[kind];
}

// What the hints tell the user to type. The service opens these logins in a terminal itself.
const LOGIN_COMMANDS = {
    'codex-cli': 'codex login',
    'claude-code': 'claude auth login',
    'github-cli': 'gh auth login',
    'kiro-cli': 'kiro-cli login',
    'cursor-agent': 'agent login',
    opencode: 'opencode auth login',
    'copilot-cli': 'copilot',
    'kimi-cli': 'kimi login',
} satisfies Partial<Record<AccountApp, string>>;

type LoginApp = keyof typeof LOGIN_COMMANDS;

export function hasLoginCommand(app: AccountApp): app is LoginApp {
    return Object.hasOwn(LOGIN_COMMANDS, app);
}

export function loginCommand(app: LoginApp): string {
    return LOGIN_COMMANDS[app];
}

export function canRenewSignIn({kind, app}: Pick<ProviderInstance, 'kind' | 'app'>): boolean {
    return (kind === 'claude' && app === 'claude-code') ||
        (kind === 'codex' && app === 'codex-cli') ||
        (kind === 'antigravity' && app === 'antigravity') ||
        (kind === 'kiro' && app === 'kiro-cli');
}

export function providerIconFile(kind: ProviderKind): string {
    return `${kind}-symbolic.svg`;
}
