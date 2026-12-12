import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const privatePaths = ["/admin", "/activity", "/knowledge", "/research"];
  return {
    rules: [
      {
        userAgent: ["ClaudeBot", "GPTBot", "CCBot", "Bytespider"],
        disallow: [...privatePaths, "/graph?", "/search?"],
      },
      {
        userAgent: "*",
        disallow: [...privatePaths, "/search?"],
        allow: "/research/compare$",
      },
    ],
  };
}
