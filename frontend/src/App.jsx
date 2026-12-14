import {
  BrowserRouter,
  Routes,
  Route,
  Outlet,
  Navigate
} from "react-router-dom";

import Sidebar from "./components/sidebar";
import Navbar from "./components/Navbar";

import Dashboard from "./pages/Dashboard";
import Discover from "./pages/Discover";
import Calendar from "./pages/Calendar";
import Profile from "./pages/Profile";
import Sources from "./pages/Sources";

import "./App.css";

function Layout() {
  return (
    <div className="app">

      <Sidebar />

      <main className="main">

        <Navbar />

        <Outlet />

      </main>

    </div>
  );
}

function App() {
  return (
    <BrowserRouter>

      <Routes>

        <Route element={<Layout />}>

          <Route path="/" element={<Dashboard />} />

          <Route path="/discover" element={<Discover />} />

          <Route path="/calendar" element={<Calendar />} />

          <Route path="/profile" element={<Profile />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="*" element={<Navigate to="/" replace />} />

        </Route>

      </Routes>

    </BrowserRouter>
  );
}

export default App;
