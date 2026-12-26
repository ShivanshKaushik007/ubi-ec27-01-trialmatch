import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Search, Trash2, Edit2 } from "lucide-react";
import { apiRequest, buildQuery } from "../api/client";
import type { PaginatedMeta, Patient } from "../types/api";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

interface PatientListResp {
  items: Patient[];
  meta: PaginatedMeta;
}

const emptyForm = {
  display_name: "",
  age: "45",
  sex: "FEMALE" as "MALE" | "FEMALE" | "OTHER",
  diagnoses: "Asthma",
  current_medications: "Albuterol inhaler",
  city: "Lucknow",
  country: "India",
  latitude: "26.8467",
  longitude: "80.9462",
  lab_flags: '{\n  "fev1_pct_predicted": 68,\n  "smoker_status": "never"\n}',
};

export const PatientsPage: React.FC = () => {
  const navigate = useNavigate();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState(emptyForm);
  const [saveError, setSaveError] = useState<string | null>(null);

  const loadPatients = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQuery({ search, page: 1, page_size: 50 });
      const resp = await apiRequest<PatientListResp>(`/patients${qs}`);
      setPatients(resp.items);
      setMeta(resp.meta);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load patients.");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    void loadPatients();
  }, [loadPatients]);

  const openCreate = () => {
    setEditingId(null);
    setForm(emptyForm);
    setSaveError(null);
    setFormOpen(true);
  };

  const openEdit = (p: Patient) => {
    setEditingId(p.id);
    setForm({
      display_name: p.display_name,
      age: String(p.age),
      sex: p.sex,
      diagnoses: p.diagnoses.join(", "),
      current_medications: p.current_medications.join(", "),
      city: p.city || "",
      country: p.country,
      latitude: p.latitude !== null && p.latitude !== undefined ? String(p.latitude) : "",
      longitude: p.longitude !== null && p.longitude !== undefined ? String(p.longitude) : "",
      lab_flags: JSON.stringify(p.lab_flags || {}, null, 2),
    });
    setSaveError(null);
    setFormOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    let parsedLabs: Record<string, unknown> = {};
    try {
      parsedLabs = JSON.parse(form.lab_flags || "{}");
    } catch {
      setSaveError("Lab flags must be valid JSON (e.g. {\"hba1c_pct\": 8.2}).");
      return;
    }

    const payload = {
      display_name: form.display_name.trim(),
      age: Number(form.age),
      sex: form.sex,
      diagnoses: form.diagnoses.split(",").map((s) => s.trim()).filter(Boolean),
      current_medications: form.current_medications.split(",").map((s) => s.trim()).filter(Boolean),
      city: form.city.trim() || null,
      country: form.country.trim(),
      latitude: form.latitude ? Number(form.latitude) : null,
      longitude: form.longitude ? Number(form.longitude) : null,
      lab_flags: parsedLabs,
      is_synthetic: true,
    };

    try {
      if (editingId) {
        await apiRequest(`/patients/${editingId}`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await apiRequest("/patients", { method: "POST", body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await loadPatients();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Failed to save patient.");
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this synthetic patient profile?")) return;
    try {
      await apiRequest(`/patients/${id}`, { method: "DELETE" });
      await loadPatients();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Synthetic Patient Workspace</h1>
          <p className="text-sm text-slate-500">
            Manage de-identified synthetic profiles only ({meta?.total ?? 0} total).
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-700"
        >
          <Plus className="h-4 w-4" />
          New Synthetic Patient
        </button>
      </div>

      {/* Search Bar */}
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name, code, or country..."
          className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-teal-600 focus:outline-none"
        />
      </div>

      {/* Create/Edit Drawer Form */}
      {formOpen && (
        <form
          onSubmit={handleSave}
          className="rounded-xl border border-teal-200 bg-white p-4 shadow-sm sm:p-5"
        >
          <h2 className="mb-4 text-base font-semibold text-slate-900">
            {editingId ? "Edit Synthetic Patient" : "Create Synthetic Patient"}
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <input
              required
              placeholder="Display name"
              value={form.display_name}
              onChange={(e) => setForm({ ...form, display_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="number"
              min={0}
              max={120}
              placeholder="Age"
              value={form.age}
              onChange={(e) => setForm({ ...form, age: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={form.sex}
              onChange={(e) => setForm({ ...form, sex: e.target.value as "MALE" | "FEMALE" | "OTHER" })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="FEMALE">FEMALE</option>
              <option value="MALE">MALE</option>
              <option value="OTHER">OTHER</option>
            </select>
            <input
              placeholder="Diagnoses (comma-separated)"
              value={form.diagnoses}
              onChange={(e) => setForm({ ...form, diagnoses: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Medications (comma-separated)"
              value={form.current_medications}
              onChange={(e) => setForm({ ...form, current_medications: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="City"
              value={form.city}
              onChange={(e) => setForm({ ...form, city: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Country"
              value={form.country}
              onChange={(e) => setForm({ ...form, country: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Latitude (optional)"
              value={form.latitude}
              onChange={(e) => setForm({ ...form, latitude: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Longitude (optional)"
              value={form.longitude}
              onChange={(e) => setForm({ ...form, longitude: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="mt-3">
            <label className="mb-1 block text-xs font-medium text-slate-600">Lab Flags (JSON)</label>
            <textarea
              rows={3}
              value={form.lab_flags}
              onChange={(e) => setForm({ ...form, lab_flags: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
            />
          </div>
          {saveError && <p className="mt-2 text-xs text-rose-600">{saveError}</p>}
          <div className="mt-4 flex gap-2">
            <button
              type="submit"
              className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-700"
            >
              Save Profile
            </button>
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {/* List */}
      {loading ? (
        <LoadingState label="Loading synthetic patient profiles..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadPatients} />
      ) : patients.length === 0 ? (
        <EmptyState
          title="No synthetic patients found"
          subtitle="Create a new synthetic profile or run `python -m backend.app.seed`."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead>
              <tr className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                <th className="px-4 py-3">Profile</th>
                <th className="px-4 py-3">Age / Sex</th>
                <th className="px-4 py-3">Diagnoses</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Labs</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {patients.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{p.display_name}</p>
                    <span className="inline-block rounded bg-teal-50 px-1.5 py-0.5 font-mono text-[10px] text-teal-700">
                      {p.external_code} · SYNTHETIC
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-700">
                    {p.age} yrs · {p.sex}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {p.diagnoses.map((d) => (
                        <span
                          key={d}
                          className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-700"
                        >
                          {d}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                    {p.city ? `${p.city}, ` : ""}
                    {p.country}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                    {Object.keys(p.lab_flags || {}).length} flags
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        onClick={() => navigate(`/trials?patient_id=${p.id}`)}
                        className="rounded-lg bg-teal-50 px-2.5 py-1 text-xs font-medium text-teal-700 hover:bg-teal-100"
                      >
                        Match Trials
                      </button>
                      <button
                        onClick={() => openEdit(p)}
                        className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                        title="Edit"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => handleDelete(p.id)}
                        className="rounded-lg border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"
                        title="Delete"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
