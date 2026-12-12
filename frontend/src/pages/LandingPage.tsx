import BackendStatusIndicator from '../components/BackendStatusIndicator'

export default function LandingPage() {
  return (
    <main className="flex min-h-svh flex-col justify-center bg-slate-50 px-6 py-16 sm:px-12 lg:px-24">
      <div className="max-w-2xl">
        <h1 className="text-5xl font-semibold tracking-tight text-teal-800 sm:text-7xl">
          CareFlow
        </h1>
        <p className="mt-6 text-lg leading-relaxed text-slate-700 sm:text-xl">
          One platform for appointments, patient queues and medical records across
          all four clinic branches.
        </p>
        <div className="mt-10 border-t border-slate-300 pt-6">
          <BackendStatusIndicator />
        </div>
      </div>
    </main>
  )
}
