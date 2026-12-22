import App from '@/App';
import { HOUSEHOLD, hasHousehold, moveHouseholdOutOfQuery } from '@/lib/householdAddress';

export default function HomePage() {
  return (
    <>
      {/* Before Analytics starts, and before the app reads the address. */}
      <script dangerouslySetInnerHTML={{ __html: `(${moveHouseholdOutOfQuery})(${JSON.stringify(HOUSEHOLD)}, ${hasHousehold})` }} />
      <App />
    </>
  );
}
