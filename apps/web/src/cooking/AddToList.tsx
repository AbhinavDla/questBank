import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";

/** All the ingredients. In the shop, you tick off what's at home already. */
export function AddToList({ items }: { items: string[] }) {
  const queryClient = useQueryClient();
  const add = useMutation({
    mutationFn: () => api.POST("/me/shopping-list", { body: { items } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["shopping"] }),
  });
  if (add.isSuccess) {
    return (
      <p role="status">
        Added to <Link to="/kitchen">your shopping list</Link>.
      </p>
    );
  }
  return (
    <>
      {add.isError && <p role="alert">{add.error.message}</p>}
      <button className="quiet" disabled={add.isPending} onClick={() => add.mutate()}>
        Add these to my shopping list
      </button>
    </>
  );
}
