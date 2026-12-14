import { Bell } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";

function Navbar() {

  const location = useLocation();
  const navigate = useNavigate();

  const pageNames = {
    "/": "Dashboard",
    "/discover": "Discover Events",
    "/calendar": "Calendar",
    "/profile": "My Profile"
  };

  const currentPage = pageNames[location.pathname] || "Dashboard";

  return (
    <header className="topbar">

      <div>
        <span className="breadcrumb">
          Workspace / {currentPage}
        </span>
      </div>

      <div className="top-actions">
        <button
          className="icon-button"
          type="button"
          aria-label="Open event calendar"
          onClick={() => navigate("/calendar")}
        >
          <Bell size={19} />
        </button>

        <div className="avatar">K</div>
      </div>

    </header>
  );
}

export default Navbar;