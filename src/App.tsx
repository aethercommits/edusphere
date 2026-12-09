import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { WebSocketProvider } from '@/contexts/WebSocketContext';
import { AppShell } from '@/components/layout/AppShell';
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterSchoolPage } from '@/pages/auth/RegisterSchoolPage';
import { ForgotPasswordPage, SetupPage, VerifySchoolPage } from '@/pages/auth/AuthExtras';
import { DashboardPage } from '@/pages/dashboard/DashboardPage';
import { TasksHomeworkPage } from '@/pages/tasks/TasksHomeworkPage';
import { AttendancePage } from '@/pages/attendance/AttendancePage';
import { ExamsMarksPage } from '@/pages/exams/ExamsMarksPage';
import { AcademicSchedulePage, ResourcesPage } from '@/pages/academic/AcademicPages';
import { MessagesPage, NoticesAlertsPage } from '@/pages/communication/CommunicationPages';
import { FeesPaymentsPage } from '@/pages/fees/FeesPaymentsPage';
import { UsersEmailDomainPage } from '@/pages/users/UsersEmailDomainPage';
import { AIInsightsPage } from '@/pages/ai/AIInsightsPage';
import { DigitalIDCardPage, LibraryPage, ReceptionPage, TransportPage } from '@/pages/campus/CampusPages';
import { SchoolSettingsPage } from '@/pages/settings/SchoolSettingsPage';
import { PlatformAuditPage, PlatformPlansPage, PlatformSchoolsPage } from '@/pages/superadmin/SuperAdminPages';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15000,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f4f7fb] text-sm font-semibold text-slate-500">
        Loading EduCorner workspace...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <AppShell>{children}</AppShell>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <WebSocketProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register-school" element={<RegisterSchoolPage />} />
              <Route path="/verify-school" element={<VerifySchoolPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ForgotPasswordPage />} />
              <Route path="/setup" element={<SetupPage />} />

              <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
              <Route path="/tasks" element={<ProtectedRoute><TasksHomeworkPage /></ProtectedRoute>} />
              <Route path="/attendance" element={<ProtectedRoute><AttendancePage /></ProtectedRoute>} />
              <Route path="/exams" element={<ProtectedRoute><ExamsMarksPage /></ProtectedRoute>} />
              <Route path="/resources" element={<ProtectedRoute><ResourcesPage /></ProtectedRoute>} />
              <Route path="/academic" element={<ProtectedRoute><AcademicSchedulePage /></ProtectedRoute>} />
              <Route path="/notices" element={<ProtectedRoute><NoticesAlertsPage /></ProtectedRoute>} />
              <Route path="/messages" element={<ProtectedRoute><MessagesPage /></ProtectedRoute>} />
              <Route path="/fees" element={<ProtectedRoute><FeesPaymentsPage /></ProtectedRoute>} />
              <Route path="/users" element={<ProtectedRoute><UsersEmailDomainPage /></ProtectedRoute>} />
              <Route path="/ai-insights" element={<ProtectedRoute><AIInsightsPage /></ProtectedRoute>} />
              <Route path="/library" element={<ProtectedRoute><LibraryPage /></ProtectedRoute>} />
              <Route path="/transport" element={<ProtectedRoute><TransportPage /></ProtectedRoute>} />
              <Route path="/reception" element={<ProtectedRoute><ReceptionPage /></ProtectedRoute>} />
              <Route path="/id-card" element={<ProtectedRoute><DigitalIDCardPage /></ProtectedRoute>} />
              <Route path="/settings" element={<ProtectedRoute><SchoolSettingsPage /></ProtectedRoute>} />

              <Route path="/superadmin/schools" element={<ProtectedRoute><PlatformSchoolsPage /></ProtectedRoute>} />
              <Route path="/superadmin/plans" element={<ProtectedRoute><PlatformPlansPage /></ProtectedRoute>} />
              <Route path="/superadmin/audit" element={<ProtectedRoute><PlatformAuditPage /></ProtectedRoute>} />

              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </BrowserRouter>
        </WebSocketProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
