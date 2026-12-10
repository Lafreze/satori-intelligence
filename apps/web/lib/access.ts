import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { sessionName, validSession } from "./session";

export async function isOwner() {
  return validSession((await cookies()).get(sessionName)?.value);
}
export async function requireOwner() {
  if (!(await isOwner())) redirect("/admin");
}
