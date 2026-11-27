import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "UniAdmit - Xác suất trúng tuyển dựa trên phân vị",
  description: "Dự báo phân vị điểm chuẩn và xác suất trúng tuyển, kiểm chứng ngoài mẫu trên dữ liệu công khai",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi" className="h-full">
      <body className="min-h-full flex flex-col font-sans antialiased">
        {children}
      </body>
    </html>
  );
}
