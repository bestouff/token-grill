import {activeProvider, formatTokenCount} from './display.js';
import {formatText, type Translator} from './i18n.js';
import {displayPath} from './paths.js';
import {hasLoginCommand, loginCommand, providerMetadata} from './providerMetadata.js';
import {serviceMessage} from './serviceMessages.js';
import {durationUntil, formatDuration} from './timeMath.js';
import type {HistoryMetrics, LimitResetCredit, ProviderInstance, ProviderKind, ProviderRuntimeState, ProviderSnapshot, SignInView, UsageWindow} from './types.js';

interface ChooserAccount {
    id: string;
    displayName: string;
    shortName: string;
    accent: ProviderInstance['accent'];
    selected: boolean;
    attention: boolean;
}

export interface ChooserGroup {
    kind: ProviderKind;
    label: string;
    accounts: ChooserAccount[];
    selected: boolean;
    attention: boolean;
}

type SnapshotLookup = Pick<Map<string, Pick<ProviderSnapshot, 'errorInfo'> | null>, 'get'>;

function shortAccountName(displayName: string, providerLabel: string): string {
    const escaped = providerLabel.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const match = displayName.match(new RegExp(`^${escaped}\\s*[-:/|]\\s*(.+)$`, 'i'));
    return match ? match[1]!.trim() : displayName;
}

export function accountGroups(providers: ProviderInstance[], activeId: string, snapshots: SnapshotLookup): ChooserGroup[] {
    const enabled = providers.filter(provider => provider.enabled);
    const active = activeProvider(providers, activeId);
    const groups: ChooserGroup[] = [];
    for (const provider of enabled) {
        let group = groups.find(item => item.kind === provider.kind);
        if (!group) {
            group = {kind: provider.kind, label: providerMetadata(provider.kind).label, accounts: [], selected: false, attention: false};
            groups.push(group);
        }
        const selected = provider.id === active?.id;
        const attention = Boolean(snapshots.get(provider.id)?.errorInfo);
        group.accounts.push({
            id: provider.id,
            displayName: provider.displayName,
            shortName: shortAccountName(provider.displayName, group.label),
            accent: provider.accent,
            selected,
            attention,
        });
        group.selected ||= selected;
        group.attention ||= attention;
    }
    return groups;
}

function formatQuotaNumber(value: number): string {
    return value.toLocaleString(undefined, {maximumFractionDigits: 6});
}

function quotaValueLabel(tr: Translator, window: Partial<UsageWindow>): string {
    const {_} = tr;
    if (window.unit !== 'credits' || window.used == null || !Number.isFinite(window.used))
        return '';
    const used = formatQuotaNumber(window.used);
    if (window.limit == null || !Number.isFinite(window.limit) || window.limit <= 0)
        return formatText(_('%s credits used - pooled or unlimited'), used);
    return formatText(_('%s of %s credits'), used, formatQuotaNumber(window.limit));
}

function pastResetCaption(
    tr: Translator,
    timestamp: number,
    date: string,
    snapshot: Pick<ProviderSnapshot, 'errorInfo' | 'quotaFetchedAt'> | null,
    runtime: Pick<ProviderRuntimeState, 'completedAt' | 'sources'> | null
): string {
    const {_} = tr;
    if (runtime?.sources.limits === 'failed' && (runtime.completedAt ?? -Infinity) >= timestamp && snapshot?.errorInfo?.recovery === 'reauthenticate') {
        if ((snapshot.quotaFetchedAt ?? Infinity) < timestamp)
            return formatText(_('Reset at %s - usage is probably back to 0%% - sign in again to update'), date);
        return formatText(_('Reset at %s - sign in again to update'), date);
    }
    return formatText(_('Reset at %s - waiting for a new reading'), date);
}

export function windowCaption(
    tr: Translator,
    window: Partial<UsageWindow> | null,
    dateTime: (timestamp: number) => string,
    now = Date.now(),
    snapshot: Pick<ProviderSnapshot, 'errorInfo' | 'quotaFetchedAt'> | null = null,
    runtime: Pick<ProviderRuntimeState, 'completedAt' | 'sources'> | null = null
): string {
    const {_} = tr;
    if (!window)
        return _('No data yet');
    const quota = quotaValueLabel(tr, window);
    const parts = durationUntil(window.resetAt ?? null, now);
    let reset: string;
    if (!parts) {
        reset = _('Reset time unknown');
    } else {
        const date = dateTime(parts.timestamp);
        if (parts.expired)
            reset = pastResetCaption(tr, parts.timestamp, date, snapshot, runtime);
        else if (parts.totalMinutes < 1)
            reset = formatText(_('Resets now (%s)'), date);
        else
            reset = formatText(_('Resets in %s (%s)'), formatDuration(tr, parts, true), date);
    }
    return quota ? `${quota} - ${reset}` : reset;
}

export function creditExpiryText(tr: Translator, credit: LimitResetCredit, dateTime: (timestamp: number) => string, now = Date.now()): string {
    const {_} = tr;
    const title = credit.title || _('Usage-limit reset');
    const parts = durationUntil(credit.expiresAt, now);
    if (!parts)
        return formatText(_('%s - expiry unavailable'), title);
    const date = dateTime(parts.timestamp);
    if (parts.expired)
        return formatText(_('%s - expired (%s)'), title, date);
    return formatText(_('%s - expires in %s (%s)'), title, formatDuration(tr, parts, true), date);
}

function updatedText(tr: Translator, clockText: string, fetchedAt: number, now: number): string {
    const {_, ngettext} = tr;
    const minutes = Math.max(0, Math.floor((now - fetchedAt) / 60000));
    if (minutes < 1)
        return formatText(_('Updated %s - just now'), clockText);
    if (minutes < 60)
        return formatText(ngettext('Updated %s - %d min ago', 'Updated %s - %d min ago', minutes), clockText, minutes);
    const hours = Math.floor(minutes / 60);
    return formatText(ngettext('Updated %s - %d h ago', 'Updated %s - %d h ago', hours), clockText, hours);
}

export function refreshStatusText(
    tr: Translator,
    snapshot: Pick<ProviderSnapshot, 'quotaFetchedAt'> | null,
    runtime: Pick<ProviderRuntimeState, 'phase' | 'outcome' | 'completedAt'> | null,
    clock: (timestamp: number) => string,
    now = Date.now()
): string {
    const {_} = tr;
    switch (runtime?.phase) {
    case 'queued':
        return _('Waiting to refresh...');
    case 'fetching-limits':
        return _('Refreshing limits...');
    case 'fetching-reset-credits':
        return _('Limits updated, checking reset credits...');
    case 'scanning-history':
        return _('Limits updated, scanning history...');
    }
    const fetchedAt = snapshot?.quotaFetchedAt ?? null;
    if (runtime?.outcome === 'failed' && fetchedAt)
        return formatText(_('Refresh failed - showing data from %s'), clock(fetchedAt));
    if (runtime?.outcome === 'failed')
        return _('Refresh failed');
    if (runtime?.outcome === 'partial')
        return _('Limits updated - some sources unavailable');
    if (runtime?.outcome === 'unchanged' && runtime.completedAt)
        return formatText(_('Checked %s - no change'), clock(runtime.completedAt));
    if (fetchedAt)
        return updatedText(tr, clock(fetchedAt), fetchedAt, now);
    return _('Not refreshed yet');
}

export function historySummary(tr: Translator, metrics: HistoryMetrics): string | null {
    const {_} = tr;
    switch (metrics.state) {
    case 'unsupported':
    case 'off':
        return null;
    case 'waiting':
        return _('Local history: waiting for the first scan');
    case 'updating':
        return _('Local history: updating...');
    case 'failed':
        return _('Local history: scan failed');
    }
    const today = formatTokenCount(metrics.todayTokens);
    const month = formatTokenCount(metrics.monthTokens);
    if (metrics.monthCost === null)
        return formatText(_('Today %s tokens - 30 days %s tokens'), today, month);
    return formatText(_('Today %s tokens - 30 days %s tokens - about $%s at API prices'), today, month, metrics.monthCost.toFixed(2));
}

type HintInstance = Pick<ProviderInstance, 'kind' | 'app'>;

function withSignInHint(tr: Translator, {kind, app}: HintInstance, signIn: SignInView | null, message: string): string {
    const {_} = tr;
    if (signIn?.home)
        return formatText(_('%s Run %s with %s set to %s.'), message, signIn.login, signIn.home.variable, displayPath(signIn.home.path));
    if (app === 'opencode')
        return formatText(_('%s Open OpenCode and sign in again.'), message);
    if (app === 'copilot-cli')
        return formatText(_('%s Run %s and sign in with /login.'), message, loginCommand(app));
    const loginApp = [app, providerMetadata(kind).apps[0]].find(hasLoginCommand);
    if (loginApp)
        return formatText(_('%s Run %s.'), message, loginCommand(loginApp));
    switch (kind) {
    case 'antigravity':
        return formatText(_('%s Sign in again with Antigravity or agy.'), message);
    case 'deepseek':
        return formatText(_('%s Check the DeepSeek API key in Preferences.'), message);
    case 'cursor':
        return formatText(_('%s Open Cursor and sign in again, or run %s and add the Cursor CLI account.'), message, loginCommand('cursor-agent'));
    case 'mistral':
        return formatText(_('%s Configure an API key in Vibe setup or in the .env file of this Vibe home folder.'), message);
    default:
        return message;
    }
}

export function errorText(
    tr: Translator,
    snapshot: Pick<ProviderSnapshot, 'errorInfo' | 'signIn'> | null,
    instance: HintInstance
): string | null {
    const {_} = tr;
    if (!snapshot?.errorInfo)
        return null;
    const info = snapshot.errorInfo;
    const message = serviceMessage(tr, info);
    if (info.messageId === 'mistral.usage-forbidden')
        return formatText(_('%s Check the usage permission and seat assignment in Mistral Studio.'), message);
    switch (info.recovery) {
    case 'reauthenticate':
        return withSignInHint(tr, instance, snapshot.signIn, message);
    case 'retry':
        return formatText(_('%s Try again later.'), message);
    default:
        return message;
    }
}
