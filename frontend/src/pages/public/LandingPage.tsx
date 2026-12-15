import LinkButton from '../../components/common/LinkButton'
import TokenTicket from '../../components/common/TokenTicket'

const steps = [
  {
    title: 'Book a time that is really free',
    text: 'Choose a clinic and doctor, then pick from the times that are still open.',
  },
  {
    title: 'Check in and get a token',
    text: 'Reception gives you a token on the day. Follow your place in the queue on your phone.',
  },
  {
    title: 'Keep your record',
    text: 'Your diagnosis, treatment plan and prescriptions are in your account after the visit.',
  },
]

const teams = [
  ['Doctors', 'set their own schedule, call patients and write up each consultation.'],
  ['Receptionists', 'confirm bookings, check patients in and keep the day’s queue moving.'],
  ['Administrators', 'follow appointments and queues across all four clinics.'],
]

export default function LandingPage() {
  return (
    <>
      <title>CareFlow</title>
      <section className="bg-white">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-16 sm:px-6 lg:grid-cols-[3fr_2fr] lg:py-24">
          <div>
            <h1 className="text-4xl font-semibold tracking-tight text-teal-900 sm:text-5xl">
              See your doctor without the long wait
            </h1>
            <p className="mt-5 max-w-prose text-lg text-slate-700">
              CareFlow brings bookings, queues and medical records together for four clinic
              branches.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <LinkButton to="/register">Register as a patient</LinkButton>
              <LinkButton to="/login" variant="secondary">
                Log in
              </LinkButton>
            </div>
          </div>
          <figure className="w-full max-w-sm justify-self-center lg:justify-self-end">
            <TokenTicket token={7} doctor="General Medicine">
              <p className="text-slate-600">2 patients ahead of you</p>
            </TokenTicket>
            <figcaption className="mt-2 text-center text-sm text-slate-500">
              An example of a queue token
            </figcaption>
          </figure>
        </div>
      </section>
      <section className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-6">
        <h2 className="text-2xl font-semibold">Your visit, step by step</h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3">
          {steps.map(({ title, text }, index) => (
            <li key={title} className="border-t-2 border-teal-700 pt-4">
              <p className="font-semibold text-slate-900">
                {index + 1}. {title}
              </p>
              <p className="mt-2 text-slate-600">{text}</p>
            </li>
          ))}
        </ol>
      </section>
      <section className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold">For clinic staff</h2>
          <ul className="mt-6 max-w-prose space-y-3 text-slate-700">
            {teams.map(([team, text]) => (
              <li key={team}>
                <strong className="font-semibold text-slate-900">{team}</strong> {text}
              </li>
            ))}
          </ul>
          <p className="mt-6 text-slate-600">
            Staff log in with the account their clinic gave them.
          </p>
        </div>
      </section>
    </>
  )
}
