import type { Express } from "express";
import type { Server } from 'node:http';
import { searchFunds, fundHoldings } from "./sec";

export async function registerRoutes(
  httpServer: Server,
  app: Express
): Promise<Server> {
  /* Fund search and holdings from SEC EDGAR. Read-only, public data, no visitor data stored. */
  app.get("/api/funds/search", async (req, res) => {
    try { res.json(await searchFunds(String(req.query.q ?? ""))); }
    catch (e: any) { res.status(e.status ?? 422).json({ error: e.message }); }
  });
  app.get("/api/funds/holdings", async (req, res) => {
    try { res.json(await fundHoldings(String(req.query.ticker ?? ""))); }
    catch (e: any) { res.status(e.status ?? 422).json({ error: e.message }); }
  });

  return httpServer;
}
