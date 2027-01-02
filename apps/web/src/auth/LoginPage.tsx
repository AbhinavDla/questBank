import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import { api } from "../api/client";
import { GoogleButton, GoogleProblem } from "./GoogleButton";
import { safeNext } from "./RequireLogin";

const schema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
type LoginForm = z.infer<typeof schema>;

export function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const queryClient = useQueryClient();
  const { register, handleSubmit, formState } = useForm<LoginForm>({
    resolver: zodResolver(schema),
  });

  const login = useMutation({
    mutationFn: async (body: LoginForm) =>
      (await api.POST("/auth/login", { body })).data!,
    onSuccess: (user) => {
      queryClient.setQueryData(["me"], user);
      navigate(safeNext(params.get("next")), { replace: true });
    },
  });

  return (
    <main className="mx-auto max-w-sm px-4 py-12">
      <form onSubmit={handleSubmit((form) => login.mutate(form))} noValidate>
      <h1>Log in</h1>
      <GoogleProblem />
      <label>
        Email
        <input type="email" autoComplete="email" {...register("email")} />
      </label>
      {formState.errors.email && <p role="alert">{formState.errors.email.message}</p>}
      <label>
        Password
        <input
          type="password"
          autoComplete="current-password"
          {...register("password")}
        />
      </label>
      {formState.errors.password && (
        <p role="alert">{formState.errors.password.message}</p>
      )}
      {login.isError && <p role="alert">{login.error.message}</p>}
      <button disabled={login.isPending}>
        {login.isPending ? "Logging in…" : "Log in"}
      </button>
      </form>
      <GoogleButton />
      <p className="mt-6 text-sm">
        No account yet? <Link to={`/register?${params}`}>Create one</Link>
      </p>
      <p className="mt-3 text-sm">
        <Link to="/forgot-password">Forgot your password?</Link>
      </p>
    </main>
  );
}
