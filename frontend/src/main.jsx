import "./styles.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./context/AuthContext.jsx";
import { NetProvider } from "./context/NetContext.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <NetProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </NetProvider>
    </BrowserRouter>
  </React.StrictMode>
);
