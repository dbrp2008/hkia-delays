import type { NextConfig } from "next"

// "export" builds plain files into out/, which Flask serves.
const nextConfig: NextConfig = { output: "export" }

export default nextConfig
