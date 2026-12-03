import { apiClient } from "./apiClient.ts"
import { apiErrorWithReadableDetail } from "./blobErrorDetail.ts"
import { buildPlanPrintSearchParams, type PlanPrintOptions } from "../print/planPrintOptions.ts"

// The server prints the plan in a browser of its own, waits for every picture
// and font, and only then answers, so an export can take far longer than the
// 30 seconds an ordinary request is given.
const PDF_EXPORT_TIMEOUT_MS = 120_000

// `GET /api/plans/{plan_id}/export/pdf`: the plan's cover page and the chosen
// tabs as a PDF file.
export async function exportPlanPdf(planId: string, planPrintOptions: PlanPrintOptions): Promise<Blob> {
  try {
    const response = await apiClient.get<Blob>(`/plans/${planId}/export/pdf`, {
      params: buildPlanPrintSearchParams(planPrintOptions),
      responseType: "blob",
      timeout: PDF_EXPORT_TIMEOUT_MS,
    })
    return response.data
  } catch (error: unknown) {
    throw await apiErrorWithReadableDetail(error)
  }
}
