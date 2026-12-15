import tailwind from "@tailwindcss/vite";
export default {
  plugins: [tailwind()],
  server: {
    proxy: Object.fromEntries(
      ["/auth", "/mood", "/chat", "/health"].map((p) => [
        p,
        "http://127.0.0.1:8000",
      ]),
    ),
  },
};
