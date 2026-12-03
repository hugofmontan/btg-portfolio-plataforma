import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MonteCarlo } from "./pages/MonteCarlo";
import { Performance } from "./pages/Performance";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/carteira/monte-carlo" replace />} />
        <Route path="/carteira/performance" element={<Performance />} />
        <Route path="/carteira/monte-carlo" element={<MonteCarlo />} />
        <Route path="*" element={<Navigate to="/carteira/monte-carlo" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
