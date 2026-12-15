import { RouterProvider } from 'react-router/dom'
import AuthProvider from './context/AuthProvider'
import ToastProvider from './context/ToastProvider'
import { router } from './routes/router'

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </ToastProvider>
  )
}
