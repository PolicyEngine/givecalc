import App from '@/App';
import { ANSWER, HOUSEHOLD, moveHouseholdOutOfQuery } from '@/lib/householdAddress';

export default function HomePage() {
  return (
    <>
      {/* Before Analytics starts, and before the app reads the address. */}
      <script dangerouslySetInnerHTML={{ __html: `(${moveHouseholdOutOfQuery})(${JSON.stringify(HOUSEHOLD)}, ${JSON.stringify(ANSWER)})` }} />
      <App />
    </>
  );
}
