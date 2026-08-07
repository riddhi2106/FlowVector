import { useCallback, useEffect, useState } from "react";
import { usePlaidLink } from "react-plaid-link";
import {
  exchangePlaidToken,
  fetchPlaidLinkToken,
  fetchPlaidStatus,
  syncPlaid,
  syncPlaidSandboxDemo,
  type PlaidStatus,
} from "../api/client";

interface PlaidConnectProps {
  projectId: string;
  onSynced?: () => void;
}

export default function PlaidConnect({ projectId, onSynced }: PlaidConnectProps) {
  const [status, setStatus] = useState<PlaidStatus | null>(null);
  const [linkToken, setLinkToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accountName, setAccountName] = useState("Business Checking");

  const refreshStatus = useCallback(() => {
    setLoading(true);
    fetchPlaidStatus(projectId)
      .then(setStatus)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [projectId]);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  const onSuccess = useCallback(
    async (publicToken: string) => {
      setBusy(true);
      setError(null);
      try {
        await exchangePlaidToken(projectId, publicToken, accountName);
        await syncPlaid(projectId);
        refreshStatus();
        onSynced?.();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to link bank account");
      } finally {
        setBusy(false);
        setLinkToken(null);
      }
    },
    [projectId, accountName, onSynced, refreshStatus],
  );

  const { open, ready } = usePlaidLink({
    token: linkToken,
    onSuccess,
    onExit: () => setLinkToken(null),
  });

  useEffect(() => {
    if (linkToken && ready) {
      open();
    }
  }, [linkToken, ready, open]);

  async function handleConnect() {
    setBusy(true);
    setError(null);
    try {
      const { link_token } = await fetchPlaidLinkToken(projectId);
      setLinkToken(link_token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start Plaid Link");
    } finally {
      setBusy(false);
    }
  }

  async function handleSync() {
    setBusy(true);
    setError(null);
    try {
      await syncPlaid(projectId);
      refreshStatus();
      onSynced?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sync failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSandboxDemo() {
    setBusy(true);
    setError(null);
    try {
      await syncPlaidSandboxDemo(projectId);
      refreshStatus();
      onSynced?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sandbox demo failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 text-sm text-slate-400">
        Checking bank connection…
      </div>
    );
  }

  if (error && !status) {
    return (
      <div className="rounded-xl border border-red-900/50 bg-red-950/30 p-5">
        <h2 className="font-semibold text-red-300">Bank connection unavailable</h2>
        <p className="mt-1 text-sm text-red-200/80">{error}</p>
        <button
          type="button"
          onClick={refreshStatus}
          className="mt-3 text-sm text-brand-400 hover:text-brand-300"
        >
          Retry
        </button>
      </div>
    );
  }

  if (status && !status.configured) {
    return (
      <div className="rounded-xl border border-amber-800/50 bg-amber-950/20 p-5">
        <h2 className="font-semibold text-amber-200">Plaid not configured</h2>
        <p className="mt-1 text-sm text-amber-100/80">
          Add <code className="text-amber-200">PLAID_CLIENT_ID</code> and{" "}
          <code className="text-amber-200">PLAID_SECRET</code> to your backend{" "}
          <code className="text-amber-200">.env</code> to connect live bank accounts. You can
          still upload bank statement PDFs manually.
        </p>
      </div>
    );
  }

  if (!status) {
    return null;
  }

  const plaid = status;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Bank connection</h2>
          <p className="mt-1 text-sm text-slate-400">
            {plaid.connected
              ? `Connected: ${plaid.account_name ?? "Plaid account"}`
              : "Connect a bank account to auto-sync transactions into cash-flow analysis."}
          </p>
          {plaid.connected && plaid.last_synced_at && (
            <p className="mt-1 text-xs text-slate-500">
              Last synced {new Date(plaid.last_synced_at).toLocaleString()}
              {plaid.transaction_count != null && ` · ${plaid.transaction_count} transactions`}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {plaid.connected ? (
            <button
              type="button"
              onClick={handleSync}
              disabled={busy}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
            >
              {busy ? "Syncing…" : "Sync now"}
            </button>
          ) : (
            <>
              <input
                type="text"
                value={accountName}
                onChange={(e) => setAccountName(e.target.value)}
                placeholder="Account name"
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
              />
              <button
                type="button"
                onClick={handleConnect}
                disabled={busy}
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {busy ? "Connecting…" : "Connect bank"}
              </button>
            </>
          )}
          {plaid.sandbox_available && (
            <button
              type="button"
              onClick={handleSandboxDemo}
              disabled={busy}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            >
              Sandbox demo
            </button>
          )}
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}
    </div>
  );
}
