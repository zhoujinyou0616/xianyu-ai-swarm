package com.zeelin.xianyu.data.repository

import com.zeelin.xianyu.data.local.CustomerDao
import com.zeelin.xianyu.data.model.Customer
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class CustomerRepository @Inject constructor(
    private val customerDao: CustomerDao
) {
    fun getAllCustomers(): Flow<List<Customer>> = customerDao.getAllCustomers()

    suspend fun getCustomerById(id: String): Customer? = customerDao.getCustomerById(id)

    suspend fun getUnsyncedCustomers(): List<Customer> = customerDao.getUnsyncedCustomers()

    suspend fun insertCustomer(customer: Customer) = customerDao.insertCustomer(customer)

    suspend fun insertCustomers(customers: List<Customer>) =
        customerDao.insertCustomers(customers)

    suspend fun updateCustomer(customer: Customer) = customerDao.updateCustomer(customer)

    suspend fun markAsSynced(id: String) = customerDao.markAsSynced(id)

    suspend fun deleteCustomer(customer: Customer) = customerDao.deleteCustomer(customer)

    fun getTopSpenders(): Flow<List<Customer>> = customerDao.getTopSpenders()
}
