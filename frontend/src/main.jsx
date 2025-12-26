import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import { WSProvider } from "./ui/WSProvider"; // <-- make sure WSProvider.jsx exists at this path
import {AuthProvider} from "./context/AuthContext.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <AuthProvider>
    <WSProvider>
      <App />
    </WSProvider>
  </AuthProvider>
);
