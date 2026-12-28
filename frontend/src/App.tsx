import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MotionConfig } from "framer-motion";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { LoadingState } from "./components/States";

const LoginPage = lazy(() =>
  import("./pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const PatientsPage = lazy(() =>
  import("./pages/PatientsPage").then((m) => ({ default: m.PatientsPage }))
);
const TrialsPage = lazy(() =>
  import("./pages/TrialsPage").then((m) => ({ default: m.TrialsPage }))
);
const EligibilityPage = lazy(() =>
  import("./pages/EligibilityPage").then((m) => ({ default: m.EligibilityPage }))
);
const ReferralsPage = lazy(() =>
  import("./pages/ReferralsPage").then((m) => ({ default: m.ReferralsPage }))
);

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="mx-auto max-w-2xl p-8">
        <LoadingState label="Restoring session…" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <BrowserRouter>
          <Suspense
            fallback={
              <div className="p-6 lg:p-8">
                <LoadingState label="Loading workspace…" />
              </div>
            }
          >
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                element={
                  <ProtectedRoute>
                    <Layout />
                  </ProtectedRoute>
                }
              >
                <Route
                  path="/"
                  element={
                    <Suspense
                      fallback={
                        <LoadingState
                          variant="dashboard"
                          label="Loading dashboard…"
                        />
                      }
                    >
                      <DashboardPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/patients"
                  element={
                    <Suspense
                      fallback={
                        <LoadingState variant="table" label="Loading patients…" />
                      }
                    >
                      <PatientsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/trials"
                  element={
                    <Suspense
                      fallback={
                        <LoadingState variant="cards" label="Loading trials…" />
                      }
                    >
                      <TrialsPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/eligibility"
                  element={
                    <Suspense
                      fallback={
                        <LoadingState
                          variant="cards"
                          label="Loading eligibility workspace…"
                        />
                      }
                    >
                      <EligibilityPage />
                    </Suspense>
                  }
                />
                <Route
                  path="/referrals"
                  element={
                    <Suspense
                      fallback={
                        <LoadingState
                          variant="cards"
                          label="Loading referral queue…"
                        />
                      }
                    >
                      <ReferralsPage />
                    </Suspense>
                  }
                />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
        <Toaster
          position="bottom-right"
          toastOptions={{
            style: {
              background: "#faf9f6",
              color: "#1c2321",
              border: "1px solid #d7d3c8",
              boxShadow: "0 12px 32px -8px rgba(28, 35, 33, 0.14)",
              fontFamily:
                '"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
              fontSize: "13px",
            },
          }}
        />
      </AuthProvider>
    </MotionConfig>
  );
};

export default App;
