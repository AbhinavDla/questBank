import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import { api, ApiError } from "../api/client";
import { GoogleButton } from "./GoogleButton";
import { safeNext } from "./RequireLogin";

const schema = z.object({
  display_name: z.string().trim().min(1, "Tell us your name").max(40),
  email: z.email("Enter a valid email"),
  password: z.string().min(10, "Use at least 10 characters").max(128),
});
type RegisterForm = z.infer<typeof schema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams(); // an invite link survives signing up
  const queryClient = useQueryClient();
  const { register, handleSubmit, formState, setError } = useForm<RegisterForm>({
    resolver: zodResolver(schema),
  });
  const { errors } = formState;

  const signUp = useMutation({
    mutationFn: async (form: RegisterForm) => {
      const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      const units = navigator.language === "en-US" ? "lb" : "kg";
      const body = { ...form, timezone, units } as const;
      return (await api.POST("/auth/signup", { body })).data!;
    },
    onSuccess: (user) => {
      queryClient.setQueryData(["me"], user);
      const next = params.get("next"); // somebody with an invite goes there first
      navigate(next ? safeNext(next) : "/welcome", { replace: true });
    },
    onError: (error) => {
      // Put "already taken" beside the field it is about.
      const taken = error instanceof ApiError && error.status === 409;
      setError(taken ? "email" : "root", { message: error.message });
    },
  });

  return (
    <main className="mx-auto max-w-sm px-4 py-12">
      <form onSubmit={handleSubmit((form) => signUp.mutate(form))} noValidate>
      <h1>Create your account</h1>
      <label>
        Name
        <input autoComplete="name" {...register("display_name")} />
      </label>
      {errors.display_name && <p role="alert">{errors.display_name.message}</p>}
      <label>
        Email
        <input type="email" autoComplete="email" {...register("email")} />
      </label>
      {errors.email && <p role="alert">{errors.email.message}</p>}
      <label>
        Password
        <input
          type="password"
          autoComplete="new-password"
          {...register("password")}
        />
      </label>
      {errors.password && <p role="alert">{errors.password.message}</p>}
      {errors.root && <p role="alert">{errors.root.message}</p>}
      <button disabled={signUp.isPending}>Sign up</button>
      </form>
      <GoogleButton />
      <p className="mt-6 text-sm">
        Already have an account? <Link to={`/login?${params}`}>Log in</Link>
      </p>
    </main>
  );
}
