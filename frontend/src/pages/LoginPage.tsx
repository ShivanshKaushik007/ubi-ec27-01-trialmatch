import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, ArrowRight, Eye, EyeOff, Lock } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { BrandMark } from "@/components/motion/BrandMark";
import { AnimatedNumber } from "@/components/motion/AnimatedNumber";
import { ProtocolPathwaySvg } from "@/components/login/ProtocolPathwaySvg";
import { RoleMatrixCard } from "@/components/login/RoleMatrixCard";
import { FieldLabel, Input } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { DURATION, EASE_CLINICAL } from "@/lib/motion";

const verifiedMetrics = [
  { label: "Recruiting studies", value: 2443, decimals: 0, suffix: "" },
  { label: "Mapped trial sites", value: 22144, decimals: 0, suffix: "" },
  { label: "Criterion bullets", value: 40785, decimals: 0, suffix: "" },
  { label: "3-filter latency", value: 35.38, decimals: 2, suffix: " ms" },
  { label: "Abstention guard", value: 100, decimals: 0, suffix: "%" },
];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [btnState, setBtnState] = useState<StatefulButtonState>("idle");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBtnState("loading");
    try {
      await login(email, password);
      setBtnState("success");
      window.setTimeout(() => navigate("/"), 220);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Incorrect email or password.");
      setBtnState("idle");
    }
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-canvas lg:grid-cols-12">
      {/* Asymmetric left editorial panel (58% / 7 cols on desktop) */}
      <section className="editorial-dot-grid relative flex flex-col justify-between bg-forest px-6 py-8 text-ink-on-forest sm:px-10 lg:col-span-7 lg:px-14 lg:py-12">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <BrandMark tone="forest" />
            <div>
              <p className="text-[15px] font-semibold tracking-tight text-ink-on-forest">
                TrialMatch
              </p>
              <p className="eyebrow text-[10px] text-ink-on-forest-muted">
                Clinical Pre-Screening Assistant
              </p>
            </div>
          </div>
          <span className="font-data hidden rounded-md border border-ink-on-forest-muted/25 px-2.5 py-1 text-[10px] uppercase tracking-wider text-ink-on-forest-muted sm:inline-block">
            UBI-EC27-01
          </span>
        </div>

        <div className="my-10 max-w-2xl space-y-8 lg:my-0">
          <div className="space-y-4">
            <p className="eyebrow text-[11px] text-ink-on-forest-muted">
              Precision Clinical Operations
            </p>
            <h1 className="font-display text-[30px] font-medium leading-[1.12] tracking-[-0.025em] text-ink-on-forest sm:text-[42px]">
              Clinical trial pre-screening, cited down to the bullet.
            </h1>
            <p className="max-w-[58ch] text-[14px] leading-relaxed text-ink-on-forest-muted sm:text-[15px]">
              Screen de-identified synthetic profiles across recruiting ClinicalTrials.gov
              studies with transparent non-demographic fit scoring, pgvector-grounded RAG
              answers, and server-enforced human approval before referral.
            </p>
          </div>

          <ProtocolPathwaySvg />

          <div className="grid grid-cols-2 gap-x-6 gap-y-4 border-t border-ink-on-forest-muted/20 pt-6 sm:grid-cols-3 lg:grid-cols-5">
            {verifiedMetrics.map((m) => (
              <div key={m.label}>
                <p className="text-xl font-semibold leading-tight text-ink-on-forest">
                  <AnimatedNumber
                    value={m.value}
                    decimals={m.decimals}
                    suffix={m.suffix}
                    duration={560}
                  />
                </p>
                <p className="mt-0.5 text-[11px] text-ink-on-forest-muted">
                  {m.label}
                </p>
              </div>
            ))}
          </div>
        </div>

        <p className="text-[11px] text-ink-on-forest-muted">
          Public Domain ClinicalTrials.gov API v2 · Zero real patient data · Local-first AI
        </p>
      </section>

      {/* Right clean authentication sheet (42% / 5 cols on desktop) */}
      <section className="flex flex-col items-center justify-center px-6 py-10 sm:px-10 lg:col-span-5 lg:px-12">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: DURATION.overlay, ease: EASE_CLINICAL }}
          className="w-full max-w-md space-y-6"
        >
          <div className="space-y-1.5">
            <p className="eyebrow text-[10px] text-ink-3">Coordinator Sign In</p>
            <h2 className="font-display text-[26px] font-semibold tracking-[-0.02em] text-ink">
              Welcome back
            </h2>
            <p className="text-[13px] text-ink-2">
              Authenticate to access synthetic patient profiles, trial ranking, and the referral gate.
            </p>
          </div>

          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-2xl border border-rule bg-surface p-6 shadow-hairline"
          >
            <div>
              <FieldLabel htmlFor="email">Email address</FieldLabel>
              <Input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="coordinator@trialmatch.local"
              />
            </div>

            <div>
              <FieldLabel htmlFor="password">Password</FieldLabel>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1 text-ink-3 transition-colors hover:bg-well hover:text-ink"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>

            <AnimatePresence initial={false}>
              {error && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: DURATION.control, ease: EASE_CLINICAL }}
                  className="overflow-hidden"
                >
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-lg border border-critical/25 bg-critical-soft px-3 py-2.5 text-xs text-critical"
                  >
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{error}</span>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <StatefulButton
              type="submit"
              state={btnState}
              loadingLabel="Signing in…"
              successLabel="Signed in"
              size="lg"
              className="w-full"
            >
              <Lock className="h-3.5 w-3.5" />
              <span>Sign in to workspace</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </StatefulButton>
          </form>

          <RoleMatrixCard />
        </motion.div>
      </section>
    </div>
  );
};
