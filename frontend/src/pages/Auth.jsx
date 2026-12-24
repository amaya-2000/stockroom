// One page for login, signup and accepting an invite.
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api, saveTokens } from "../api";
import { formValues } from "../common";

const PAGES = {
  login: { title: "Log in", url: "/auth/login/", button: "Log in" },
  signup: { title: "Create your company", url: "/auth/signup/", button: "Sign up" },
  invite: { title: "Join your team", url: "/auth/accept-invite/", button: "Join" },
};

export default function Auth({ mode }) {
  const page = PAGES[mode];
  const [params] = useSearchParams();
  const [error, setError] = useState("");

  async function submit(event) {
    const values = formValues(event);
    if (mode === "invite") values.token = params.get("token");
    try {
      saveTokens(await api(page.url, "POST", values));
      window.location.assign("/"); // reload the app, now logged in
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="auth">
      <h1>StockRoom</h1>
      <h2>{page.title}</h2>
      <form className="card" onSubmit={submit}>
        <div className="grid">
          {mode === "signup" && (
            <label className="field">Company name<input name="company_name" required /></label>
          )}
          {mode !== "login" && (
            <label className="field">Your name<input name="full_name" required /></label>
          )}
          {mode !== "invite" && (
            <label className="field">Email<input name="email" type="email" required /></label>
          )}
          <label className="field">
            Password<input name="password" type="password" minLength={8} required />
          </label>
        </div>
        {error && <p className="message error">{error}</p>}
        <div className="actions"><button>{page.button}</button></div>
      </form>
      {mode === "login" && <p>New company? <Link to="/signup">Sign up</Link></p>}
      {mode === "signup" && <p>Already registered? <Link to="/login">Log in</Link></p>}
    </div>
  );
}
