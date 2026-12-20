import { redirect } from "next/navigation";

/** Legacy URL — permanent product route is /loomcircle. */
export default function WarRoomRedirectPage() {
  redirect("/loomcircle");
}
