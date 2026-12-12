export const STATES: Record<string, string> = {
  AB: "Abia", AD: "Adamawa", AK: "Akwa Ibom", AN: "Anambra", BA: "Bauchi",
  BY: "Bayelsa", BN: "Benue", BR: "Borno", CR: "Cross River", DT: "Delta",
  EB: "Ebonyi", ED: "Edo", EK: "Ekiti", EN: "Enugu", FC: "FCT Abuja",
  GB: "Gombe", IM: "Imo", JI: "Jigawa", KD: "Kaduna", KN: "Kano",
  KT: "Katsina", KB: "Kebbi", KG: "Kogi", KW: "Kwara", LA: "Lagos",
  NS: "Nasarawa", NI: "Niger", OG: "Ogun", OD: "Ondo", OS: "Osun",
  OY: "Oyo", PL: "Plateau", RV: "Rivers", SK: "Sokoto", TR: "Taraba",
  YB: "Yobe", ZF: "Zamfara",
};

// NIPOST digital postcode: STATE–LGA–DISTRICT–CLUSTER–UNIT.
const SEG_LABELS = ["State", "LGA", "District", "Cluster", "Building"];

export function CodeAnatomy({ code }: { code: string }) {
  const seg = code.replace(/-/g, " ").trim().split(/\s+/);
  if (seg.length < 5) return null;
  return (
    <div className="code-anatomy">
      <p className="code-anatomy-title muted">What your code says</p>
      <div className="code-segs">
        {seg.slice(0, 5).map((s, i) => (
          <div className="code-seg" key={i}>
            <code className="code-seg-val">{s}</code>
            <span className="code-seg-lbl">
              {i === 0 ? STATES[s] ?? "State" : SEG_LABELS[i]}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
