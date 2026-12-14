import {
  LayoutDashboard,
  Search,
  CalendarDays,
  UserRound,
  Settings,
  Activity
} from "lucide-react";

import { NavLink } from "react-router-dom";

function Sidebar() {
  const navigation = [
    { name: "Dashboard", path: "/", icon: LayoutDashboard },
    { name: "Discover Events", path: "/discover", icon: Search },
    { name: "Calendar", path: "/calendar", icon: CalendarDays },
    { name: "My Profile", path: "/profile", icon: UserRound },
    { name: "Source Monitor", path: "/sources", icon: Activity }
  ];

  return (
    <aside className="sidebar">

      <div className="logo">
        <div className="logo-icon">E</div>
        <h2>EventRadar<span> AI</span></h2>
      </div>

      <div className="nav-label">WORKSPACE</div>

      <nav>
        {navigation.map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `nav-item ${isActive ? "active" : ""}`
              }
            >
              <Icon size={19} />
              {item.name}
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-bottom">

        <NavLink className="nav-item" to="/profile">
          <Settings size={19} />
          Preferences
        </NavLink>

        <div className="profile-mini">
          <div className="avatar">K</div>
          <div>
            <strong>Student</strong>
            <small>VIT Vellore</small>
          </div>
        </div>

      </div>

    </aside>
  );
}

export default Sidebar;
