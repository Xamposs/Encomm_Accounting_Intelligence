import CompanyDetail from "@/features/companies/company-detail";

export const metadata = { title: "Επιχείρηση" };

export default async function CompanyDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <CompanyDetail companyId={id} />;
}