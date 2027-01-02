import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { ConfirmEmailPage } from "./auth/ConfirmEmailPage";
import { ForgotPasswordPage } from "./auth/ForgotPasswordPage";
import { LoginPage } from "./auth/LoginPage";
import { RegisterPage } from "./auth/RegisterPage";
import { ResetPasswordPage } from "./auth/ResetPasswordPage";
import { RequireLogin } from "./auth/RequireLogin";
import { WelcomePage } from "./auth/WelcomePage";
import { GroupsPage } from "./groups/GroupsPage";
import { JoinPage } from "./groups/JoinPage";
import { Layout } from "./Layout";
import { MoneyPage } from "./pledge/MoneyPage";
import { ProfilePage } from "./profile/ProfilePage";
import { ImportPage } from "./quests/ImportPage";
import { EditQuestPage, NewQuestPage, QuestsPage } from "./quests/QuestsPage";
import { OccurrencePage } from "./today/OccurrencePage";
import { TodayPage } from "./today/TodayPage";
import { AppearancePage } from "./theme/AppearancePage";
import { UpdateBar } from "./UpdateBar";

// Loaded when somebody opens it, so the first screen stays small.
const ProgressPage = lazy(() =>
  import("./progress/ProgressPage").then((m) => ({ default: m.ProgressPage })),
);

const KitchenPage = lazy(() =>
  import("./cooking/KitchenPage").then((m) => ({ default: m.KitchenPage })),
);

const ScreenTimePage = lazy(() =>
  import("./profile/ScreenTimePage").then((m) => ({ default: m.ScreenTimePage })),
);

const WeekPage = lazy(() =>
  import("./progress/WeekPage").then((m) => ({ default: m.WeekPage })),
);

const WorkoutsPage = lazy(() =>
  import("./gym/WorkoutsPage").then((m) => ({ default: m.WorkoutsPage })),
);

const ApplicationsPage = lazy(() =>
  import("./internships/ApplicationsPage").then((m) => ({ default: m.ApplicationsPage })),
);

const GroupPage = lazy(() =>
  import("./groups/GroupPage").then((m) => ({ default: m.GroupPage })),
);

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <UpdateBar />
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/confirm-email" element={<ConfirmEmailPage />} />
          <Route element={<RequireLogin />}>
            <Route element={<Layout />}>
              <Route path="/welcome" element={<WelcomePage />} />
              <Route path="/today" element={<TodayPage />} />
              <Route path="/occurrences/:id" element={<OccurrencePage />} />
              <Route path="/quests" element={<QuestsPage />} />
              <Route path="/quests/new" element={<NewQuestPage />} />
              <Route path="/quests/import" element={<ImportPage />} />
              <Route path="/quests/:id" element={<EditQuestPage />} />
              <Route path="/money" element={<MoneyPage />} />
              <Route path="/kitchen" element={<KitchenPage />} />
              <Route path="/screen-time" element={<ScreenTimePage />} />
              <Route path="/week" element={<WeekPage />} />
              <Route path="/progress" element={<ProgressPage />} />
              <Route path="/applications" element={<ApplicationsPage />} />
              <Route path="/groups" element={<GroupsPage />} />
              <Route path="/groups/:id" element={<GroupPage />} />
              <Route path="/join/:code" element={<JoinPage />} />
              <Route path="/workouts" element={<WorkoutsPage />} />
              <Route path="/appearance" element={<AppearancePage />} />
              <Route path="/profile" element={<ProfilePage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/today" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
