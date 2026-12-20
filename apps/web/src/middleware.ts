import { NextResponse, type NextRequest } from "next/server";
import { isPublicPath } from "@/lib/route-guard";

const SESSION_COOKIE = process.env.NEXT_PUBLIC_SESSION_COOKIE ?? "voxloom_session";

/**
 * Optimistic route protection: redirects to /login when the session cookie is absent.
 * The cookie is set by the API on `localhost`, which browsers share across ports.
 * The real authority is the API — the app shell calls `/auth/me` and bounces to /login on 401.
 */
export function middleware(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  if (isPublicPath(pathname)) return NextResponse.next();

  if (!req.cookies.get(SESSION_COOKIE)?.value) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    if (pathname !== "/") url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  // Skip Next internals, brand assets and any file with an extension.
  matcher: ["/((?!_next/|brand/|api/|.*\\..*).*)"],
};
