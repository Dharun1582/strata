import { Loader2 } from "lucide-react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router";
import { ApiError } from "./api/client";
import { useMe } from "./api/hooks";
import { Layout } from "./components/Layout";
import { AlbumPage } from "./pages/AlbumPage";
import { AlbumsPage } from "./pages/AlbumsPage";
import { LoginPage } from "./pages/LoginPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { PhotosPage } from "./pages/PhotosPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SetupStoragePage } from "./pages/SetupStoragePage";
import { UploadProvider } from "./uploads/UploadProvider";

export function FullPageSpinner() {
  return (
    <div className="flex h-full items-center justify-center">
      <Loader2 className="animate-spin text-stone-400" />
    </div>
  );
}

/** Sends the user to the right step: sign in → choose username → connect storage → app. */
function Gate({ step }: { step: "onboarding" | "setup" | "app" }) {
  const me = useMe();
  const location = useLocation();

  if (me.isPending) return <FullPageSpinner />;
  if (me.isError) {
    if (me.error instanceof ApiError && me.error.status === 401) return <Navigate to="/login" replace />;
    return <p className="p-8 text-sm text-red-600">Couldn't reach the Strata API: {me.error.message}</p>;
  }

  const user = me.data;
  const needed = user.needs_onboarding ? "onboarding" : !user.storage_backend ? "setup" : "app";
  if (step === "onboarding" && needed !== "onboarding") return <Navigate to="/" replace />;
  if (step !== "onboarding" && needed === "onboarding") return <Navigate to="/onboarding" replace />;
  if (step === "app" && needed === "setup" && location.pathname !== "/settings")
    return <Navigate to="/setup" replace />;
  if (step === "setup" && needed === "app") return <Navigate to="/" replace />;
  return <Outlet />;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<Gate step="onboarding" />}>
        <Route path="/onboarding" element={<OnboardingPage />} />
      </Route>
      <Route element={<Gate step="setup" />}>
        <Route path="/setup" element={<SetupStoragePage />} />
      </Route>
      <Route element={<Gate step="app" />}>
        <Route
          element={
            <UploadProvider>
              <Layout />
            </UploadProvider>
          }
        >
          <Route index element={<PhotosPage />} />
          <Route path="albums" element={<AlbumsPage />} />
          <Route path="albums/:id" element={<AlbumPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
