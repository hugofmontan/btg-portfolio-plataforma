import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
// DEMO clientes (início)
import { ClientePage } from "./clientes/ClientePage";
import { ClientesPage } from "./clientes/ClientesPage";
import { SessaoProvider } from "./clientes/sessao";
// DEMO clientes (fim)
import { MonteCarlo } from "./pages/MonteCarlo";
import { Performance } from "./pages/Performance";

export default function App() {
  return (
    <BrowserRouter>
      {/* DEMO clientes: SessaoProvider guarda o cliente em sessão (selo da sub-navegação) */}
      <SessaoProvider>
        <Routes>
          <Route path="/" element={<Navigate to="/carteira/monte-carlo" replace />} />
          <Route path="/carteira/performance" element={<Performance />} />
          <Route path="/carteira/monte-carlo" element={<MonteCarlo />} />
          {/* DEMO clientes (início) */}
          <Route path="/clientes" element={<ClientesPage />} />
          <Route path="/clientes/:id" element={<ClientePage />} />
          <Route path="/clientes/:id/agente" element={<ClientePage />} />
          {/* DEMO clientes (fim) */}
          <Route path="*" element={<Navigate to="/carteira/monte-carlo" replace />} />
        </Routes>
      </SessaoProvider>
    </BrowserRouter>
  );
}
