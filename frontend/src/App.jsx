import { useState } from "react";
import { BookOpen, Search, Settings2 } from "lucide-react";
import SearchPage from "./pages/SearchPage";
import AdminPage from "./pages/AdminPage";

export default function App() {
  const [page, setPage] = useState("search");

  return <main className="shell">
    <header>
      <div className="brand"><BookOpen size={23} /> <span>Guidely</span></div>
      <nav className="main-nav" aria-label="Main navigation">
        <button className={page === "search" ? "active" : ""} onClick={() => setPage("search")}><Search size={16} /> Search</button>
        <button className={page === "admin" ? "active" : ""} onClick={() => setPage("admin")}><Settings2 size={16} /> Admin</button>
      </nav>
      <span className="status"><i /> Knowledge base online</span>
    </header>
    <section className="workspace">{page === "search" ? <SearchPage /> : <AdminPage />}</section>
  </main>;
}
