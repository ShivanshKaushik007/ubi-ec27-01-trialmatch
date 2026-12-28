import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MotionConfig } from "framer-motion";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { LoadingState } from "./components/States";
import { DashboardPage } from "./pages/DashboardPage";
import { EligibilityPage } from "./pages/EligibilityPage";
import { LoginPage } from "./pages/LoginPage";
import { PatientsPage } from "./pages/PatientsPage";
import { ReferralsPage } from "./pages/ReferralsPage";
import { TrialsPage } from "./pages/TrialsPage";

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-8"><LoadingState label="Restoring session..." /></div>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route path="/" element={<DashboardPage />} />
              <Route path="/patients" element={<PatientsPage />} />
              <Route path="/trials" element={<TrialsPage />} />
              <Route path="/eligibility" element={<EligibilityPage />} />
              <Route path="/referrals" element={<ReferralsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
        <Toaster
          position="bottom-right"
          toastOptions={{
            style: {
              background: "#faf9f6",
              color: "#1c2321",
              border: "1px solid #d7d3c8",
              boxShadow: "0 12px 32px -8px rgba(28, 35, 33, 0.14)",
              fontFamily: '"Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif',
              fontSize: "13px",
            },
          }}
        />
      </AuthProvider>
    </MotionConfig>
  );
};

export default App;
