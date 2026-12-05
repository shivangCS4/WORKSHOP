import { Footer } from "@/components/Footer";
import { ForgeWorkbench } from "@/components/ForgeWorkbench";
import { Navbar } from "@/components/Navbar";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-forge-bg text-forge-ink">
      <Navbar />
      <ForgeWorkbench />
      <Footer />
    </div>
  );
}
