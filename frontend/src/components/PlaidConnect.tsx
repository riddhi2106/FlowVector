import { useCallback, useEffect, useState } from "react";
import { usePlaidLink } from "react-plaid-link";
import {
  exchangePlaidToken,
  fetchPlaidLinkToken,
  plaidSandboxDemo,
  syncPlaid,
} from "../api/client";

interface PlaidConnectProps {
  onComplete: () => void;
  onError: (message: string) => void;
  onRunning: (message: string) => void;
}

export default function PlaidConnect({ onComplete, onError, onRunning }: PlaidConnectProps) {
  const [linkToken, setLinkToken] = useState<string | null>(null);
  const [loadingToken, setLoadingToken] = useState(false);

  useEffect(() => {
    setLoadingToken(true);
    fetchPlaidLinkToken()
      .then(setLinkToken)
      .catch(() => setLinkToken(null))
      .finally(() => setLoadingToken(false));
  }, []);

  const handleSuccess = useCallback(
    async (publicToken: string) => {
      onRunning("Linking Plaid account and syncing transactions…");
      try {
        await exchangePlaidToken(publicToken, "Plaid Checking");
        await syncPlaid(true);
        onComplete();
      } catch (e) {
        onError(e instanceof Error ? e.message : "Plaid sync failed");
      }
    },
    [onComplete, onError, onRunning],
  );

  const { open, ready } = usePlaidLink({
    token: linkToken,
    onSuccess: (public_token) => {
      void handleSuccess(public_token);
    },
  });

  async function handleSandboxDemo() {
    onRunning("Creating sandbox bank connection and running analysis…");
    try {
      await plaidSandboxDemo();
      onComplete();
    } catch (e) {
      onError(e instanceof Error ? e.message : "Sandbox demo failed");
    }
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-6">
      <h2 className="text-lg font-semibold">Connect bank (Plaid)</h2>
      <p className="mt-2 text-sm text-slate-400">
        Sync transactions from a linked account instead of uploading CSV.
      </p>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row">
        <button
          type="button"
          disabled={!ready || loadingToken || !linkToken}
          onClick={() => open()}
          className="rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
        >
          {loadingToken ? "Loading Plaid…" : "Connect with Plaid Link"}
        </button>
        <button
          type="button"
          onClick={() => void handleSandboxDemo()}
          className="rounded-lg border border-slate-700 px-4 py-2.5 text-sm font-medium text-slate-300 hover:bg-slate-800"
        >
          Sandbox demo (no Link UI)
        </button>
      </div>
      {!linkToken && !loadingToken && (
        <p className="mt-3 text-xs text-amber-400/80">
          Plaid not configured — set PLAID_CLIENT_ID and PLAID_SECRET, or use Sandbox demo if
          credentials are set.
        </p>
      )}
    </div>
  );
}
