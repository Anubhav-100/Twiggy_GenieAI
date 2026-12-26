import { useState, type FormEvent } from "react";
import { LogIn, LogOut, ShieldCheck, Sparkles, UserPlus } from "lucide-react";
import type { DietType, UserResponse } from "../types/commerce";

interface AuthBarProps {
  user: UserResponse | null;
  isBusy: boolean;
  onLogin: (email: string, password: string) => Promise<void>;
  onSignup: (payload: {
    email: string;
    password: string;
    city: string;
    diet: DietType;
    allergens: string[];
    default_budget?: number;
  }) => Promise<void>;
  onQuickEvalSession: (profile: {
    diet: DietType;
    allergens: string[];
    city: string;
    budget?: number;
  }) => Promise<void>;
  onLogout: () => void;
}

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS: DietType[] = ["veg", "jain", "eggetarian", "nonveg"];

export function AuthBar({
  user,
  isBusy,
  onLogin,
  onSignup,
  onQuickEvalSession,
  onLogout,
}: AuthBarProps) {
  const [mode, setMode] = useState<"eval" | "login" | "signup">("eval");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergensText, setAllergensText] = useState("peanut");
  const [budgetText, setBudgetText] = useState("500");

  if (user) {
    const profile = user.profile;
    return (
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-xs bg-slate-800/80 border border-slate-700 rounded-xl px-3 py-1.5">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
          <span className="text-slate-200 font-medium">{user.email}</span>
          {profile && (
            <span className="text-slate-400">
              • {profile.city || "Any city"} • {profile.diet}
              {profile.allergens.length > 0 ? ` • no ${profile.allergens.join(", ")}` : ""}
              {profile.default_budget ? ` • ₹${profile.default_budget}` : ""}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    );
  }

  const parsedAllergens = allergensText
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const parsedBudget = budgetText.trim() ? Number(budgetText) : undefined;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (mode === "eval") {
      await onQuickEvalSession({
        diet,
        allergens: parsedAllergens,
        city,
        budget: parsedBudget,
      });
    } else if (mode === "login") {
      await onLogin(email, password);
    } else {
      await onSignup({
        email,
        password,
        city,
        diet,
        allergens: parsedAllergens,
        default_budget: parsedBudget,
      });
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2 text-xs">
      <div className="flex rounded-lg bg-slate-950 border border-slate-800 p-0.5">
        <button
          type="button"
          onClick={() => setMode("eval")}
          className={`px-2.5 py-1 rounded-md transition ${
            mode === "eval" ? "bg-amber-500 text-slate-950 font-semibold" : "text-slate-400"
          }`}
        >
          Quick Demo
        </button>
        <button
          type="button"
          onClick={() => setMode("login")}
          className={`px-2.5 py-1 rounded-md transition ${
            mode === "login" ? "bg-amber-500 text-slate-950 font-semibold" : "text-slate-400"
          }`}
        >
          Login
        </button>
        <button
          type="button"
          onClick={() => setMode("signup")}
          className={`px-2.5 py-1 rounded-md transition ${
            mode === "signup" ? "bg-amber-500 text-slate-950 font-semibold" : "text-slate-400"
          }`}
        >
          Signup
        </button>
      </div>

      {mode !== "eval" && (
        <>
          <input
            type="email"
            required
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-slate-100 w-40"
          />
          <input
            type="password"
            required
            minLength={mode === "signup" ? 8 : 1}
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-slate-100 w-28"
          />
        </>
      )}

      {mode !== "login" && (
        <>
          <select
            aria-label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2 py-1.5 text-slate-100"
          >
            {CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            aria-label="Diet"
            value={diet}
            onChange={(e) => setDiet(e.target.value as DietType)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2 py-1.5 text-slate-100"
          >
            {DIETS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <input
            type="text"
            aria-label="Allergens"
            placeholder="Allergens (comma)"
            value={allergensText}
            onChange={(e) => setAllergensText(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-slate-100 w-28"
          />
          <input
            type="number"
            aria-label="Budget"
            placeholder="Budget"
            value={budgetText}
            onChange={(e) => setBudgetText(e.target.value)}
            className="rounded-lg bg-slate-950 border border-slate-700 px-2 py-1.5 text-slate-100 w-20"
          />
        </>
      )}

      <button
        type="submit"
        disabled={isBusy}
        className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold px-3 py-1.5 transition disabled:opacity-50"
      >
        {mode === "eval" ? (
          <>
            <Sparkles className="h-3.5 w-3.5" /> Start Demo
          </>
        ) : mode === "login" ? (
          <>
            <LogIn className="h-3.5 w-3.5" /> Sign In
          </>
        ) : (
          <>
            <UserPlus className="h-3.5 w-3.5" /> Sign Up
          </>
        )}
      </button>
    </form>
  );
}
