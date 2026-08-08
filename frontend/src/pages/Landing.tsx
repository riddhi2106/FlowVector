import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const TAGLINE = "Cash-flow clarity";

export default function Landing() {
  const { user, loading, authEnabled } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">
        Loading…
      </div>
    );
  }

  if (!authEnabled || user) {
    return <Navigate to="/app" replace />;
  }

  return (
    <div className="landing-root min-h-screen bg-slate-950 text-slate-100 antialiased">
      <style>{`
        .landing-root {
          font-family: "DM Sans", system-ui, sans-serif;
        }

        .landing-hero {
          position: relative;
          min-height: 100vh;
          min-height: 100dvh;
          overflow: hidden;
          display: flex;
          flex-direction: column;
        }

        .landing-hero-bg {
          position: absolute;
          inset: 0;
          background:
            radial-gradient(ellipse 80% 55% at 85% 10%, rgba(20, 184, 166, 0.18) 0%, transparent 55%),
            radial-gradient(ellipse 60% 50% at 0% 90%, rgba(13, 148, 136, 0.12) 0%, transparent 50%),
            linear-gradient(165deg, #020617 0%, #0f172a 48%, #020617 100%);
        }

        .landing-hero-flow {
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          opacity: 0.7;
          animation: fv-drift 20s ease-in-out infinite alternate;
        }

        @keyframes fv-drift {
          from { transform: translate3d(0, 0, 0) scale(1); }
          to { transform: translate3d(-1.5%, 1%, 0) scale(1.03); }
        }

        @keyframes fv-rise {
          from { opacity: 0; transform: translateY(16px); }
          to { opacity: 1; transform: translateY(0); }
        }

        .landing-rise {
          animation: fv-rise 0.85s cubic-bezier(0.22, 1, 0.36, 1) both;
        }
        .landing-rise-delay-1 { animation-delay: 0.1s; }
        .landing-rise-delay-2 { animation-delay: 0.2s; }
        .landing-rise-delay-3 { animation-delay: 0.3s; }

        .landing-brand {
          font-weight: 700;
          font-size: clamp(3rem, 11vw, 6.5rem);
          line-height: 0.95;
          letter-spacing: -0.03em;
          color: #14b8a6;
        }

        .landing-tagline {
          margin-top: 0.75rem;
          font-size: clamp(1.05rem, 2.4vw, 1.35rem);
          font-weight: 500;
          letter-spacing: -0.01em;
          color: #94a3b8;
        }

        .landing-headline {
          font-weight: 600;
          font-size: clamp(1.25rem, 2.8vw, 1.75rem);
          line-height: 1.3;
          letter-spacing: -0.02em;
          color: #e2e8f0;
          max-width: 28ch;
        }

        .landing-support {
          font-size: 0.98rem;
          line-height: 1.55;
          color: #94a3b8;
          max-width: 40ch;
        }
      `}</style>

      <section className="landing-hero" aria-label="FlowVector">
        <div className="landing-hero-bg" aria-hidden="true" />
        <svg
          className="landing-hero-flow"
          viewBox="0 0 1440 900"
          preserveAspectRatio="xMidYMid slice"
          aria-hidden="true"
        >
          <path
            d="M-40 520 C 180 440, 320 620, 520 540 S 860 420, 1080 510 1380 620, 1480 560"
            fill="none"
            stroke="#14b8a6"
            strokeWidth="2"
            opacity="0.35"
          />
          <path
            d="M-40 580 C 220 500, 360 680, 560 600 S 900 480, 1120 570 1400 680, 1500 620"
            fill="none"
            stroke="#64748b"
            strokeWidth="1.25"
            opacity="0.35"
          />
          <path
            d="M-20 220 C 260 300, 420 140, 640 220 S 980 340, 1200 240 1420 160, 1500 200"
            fill="none"
            stroke="#0d9488"
            strokeWidth="1.25"
            opacity="0.25"
          />
        </svg>

        <header className="relative z-10 flex items-center justify-between border-b border-slate-800/80 px-6 py-4 md:px-10">
          <div className="landing-rise">
            <p className="text-lg font-bold tracking-tight text-brand-500">FlowVector</p>
            <p className="text-xs text-slate-400">{TAGLINE}</p>
          </div>
          <Link
            to="/login"
            className="landing-rise landing-rise-delay-1 text-sm font-medium text-slate-300 transition hover:text-brand-400"
          >
            Sign in
          </Link>
        </header>

        <div className="relative z-10 flex flex-1 flex-col justify-end px-6 pb-16 pt-12 md:px-10 md:pb-20">
          <div className="landing-rise">
            <p className="landing-brand">FlowVector</p>
            <p className="landing-tagline">{TAGLINE}</p>
          </div>
          <h1 className="landing-rise landing-rise-delay-1 landing-headline mt-8">
            Turn bank PDFs and invoices into a clear cash outlook.
          </h1>
          <p className="landing-rise landing-rise-delay-2 landing-support mt-4">
            See runway, forecasts, and early warnings from the documents you already have —
            deterministic numbers first, AI only to explain.
          </p>
          <div className="landing-rise landing-rise-delay-3 mt-8 flex flex-wrap items-center gap-4">
            <Link
              to="/login"
              className="rounded-lg bg-brand-600 px-6 py-3 text-sm font-medium text-white transition hover:bg-brand-700"
            >
              Get started
            </Link>
            <Link
              to="/login"
              className="rounded-lg px-3 py-3 text-sm font-medium text-slate-300 transition hover:text-brand-400"
            >
              Sign in to your workspace
            </Link>
          </div>
        </div>
      </section>

      <section className="border-t border-slate-800 bg-slate-900/50 px-6 py-16 md:px-10">
        <div className="mx-auto max-w-5xl">
          <h2 className="text-2xl font-bold tracking-tight text-slate-100">
            From PDF to cash outlook
          </h2>
          <p className="mt-2 max-w-xl text-sm text-slate-400">
            Built for small businesses that live in bank portals and invoice folders — not
            spreadsheets.
          </p>
          <div className="mt-10 grid gap-10 md:grid-cols-3">
            <div>
              <h3 className="text-lg font-semibold text-brand-500">1. Extract</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">
                Upload statements, invoices, and receipts. Fields are grounded against the source
                text.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold text-brand-500">2. Reconcile</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">
                Matching invoice lines are deduplicated against the bank so totals stay honest.
              </p>
            </div>
            <div>
              <h3 className="text-lg font-semibold text-brand-500">3. Act</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">
                Burn, runway, and forecast come from deterministic models — with a short AI summary
                you can trust.
              </p>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-800 px-6 py-8 md:px-10">
        <div className="mx-auto flex max-w-5xl flex-wrap items-end justify-between gap-4">
          <div>
            <p className="font-bold tracking-tight text-brand-500">FlowVector</p>
            <p className="text-xs text-slate-500">{TAGLINE}</p>
          </div>
          <Link to="/login" className="text-sm font-medium text-brand-400 hover:text-brand-300">
            Sign in
          </Link>
        </div>
      </footer>
    </div>
  );
}
