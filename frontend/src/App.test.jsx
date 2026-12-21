import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App.jsx";

const stages = Array.from({ length: 9 }, (_, i) => ({
  number: i + 1,
  title: `Stage ${i + 1}`,
  status: "pending",
  output: null,
}));
const project = {
  name: "shop", idea: "Stock", current: 1, stages, draft: "A proposal", log: [],
  testsPassed: false, testReport: "", scanReport: "", traceability: "", folder: "x",
};

function serve(answer) {
  const fetch = vi.fn(async (url, options) => answer(url, options));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
const json = (data, ok = true) => ({ ok, json: async () => data });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

test("approval needs a reason and is sent with the protective header", async () => {
  window.location.hash = "shop";
  const fetch = serve((url) => json(url === "/api/projects" ? ["shop"] : project));
  render(<App />);

  const approve = await screen.findByRole("button", { name: "Approve" });
  expect(approve.disabled).toBe(true);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "good" } });
  fireEvent.click(approve);

  await waitFor(() => {
    const [, options] = fetch.mock.calls.find(([url]) => url.endsWith("/approve"));
    expect(options.headers["X-SDLC"]).toBe("1");
    expect(JSON.parse(options.body)).toEqual({ reason: "good" });
  });
});

test("tests are not run if the developer says no", async () => {
  window.location.hash = "shop";
  const atTesting = { ...project, current: 5 };
  const fetch = serve((url) => json(url === "/api/projects" ? [] : atTesting));
  vi.stubGlobal("confirm", () => false);
  render(<App />);

  fireEvent.click(await screen.findByRole("button", { name: "Run tests" }));

  expect(fetch.mock.calls.some(([url]) => url.endsWith("/run-tests"))).toBe(false);
});

test("a refusal from the server is shown", async () => {
  window.location.hash = "gone";
  serve((url) => (url === "/api/projects" ? json([]) : json({ detail: "No such project." }, false)));
  render(<App />);

  expect((await screen.findByRole("alert")).textContent).toBe("No such project.");
});
